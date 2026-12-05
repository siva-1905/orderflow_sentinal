
"""Run one automatic recovery cycle for diagnosed incidents.

Downstream services are simulated through the backend event stream.
All recovery action types currently use the same simulated operation.
"""

from typing import Any

import httpx

from contracts.enums import FailureType, RecoveryAction
from recovery.api_client import RecoveryAPIClient, RecoveryAPIError
from recovery.coordinator import coordinate_recovery
from recovery.idempotency import build_idempotency_key
from recovery.simulated_ops import (
    simulated_operation,
    verify_simulated_recovery,
)


MAX_AUTO_ATTEMPTS = 3


def _record(
    incident_id: str,
    action: str,
    result: str,
    final_status: str,
    reason: str,
) -> dict:
    """Build one consistent result record for an incident."""

    return {
        "incident_id": incident_id,
        "action": action,
        "result": result,
        "final_status": final_status,
        "reason": reason,
    }


def _error_record(
    incident_id: str,
    action: str,
    exc: RecoveryAPIError,
) -> dict:
    """Convert a final backend error into an incident result."""

    return _record(
        incident_id,
        action,
        "blocked",
        "needs_attention",
        f"Backend refused recovery: HTTP {exc.status_code}, "
        f"{exc.code}. No retry was attempted.",
    )


def _latest_payment_event(api: RecoveryAPIClient, incident: dict):
    """Return the newest payment event, if one exists."""

    events = api.get_events(
        incident["order_id"],
        service="payment",
    )

    if not events:
        return None

    return max(
        events,
        key=lambda event: (
            event.get("timestamp", ""),
            event.get("event_id", ""),
        ),
    )


def _run_incident(api: RecoveryAPIClient, incident: dict) -> dict:
    """Run automatic recovery attempts for one diagnosed incident."""

    incident_id = incident["incident_id"]

    resolution = api.get_resolution(incident_id)

    if resolution:
        action_type = RecoveryAction(resolution["action_type"])
    else:
        action_type = RecoveryAction.RETRY

    action_name = action_type.value

    # Uncertain payments must never be automatically retried.
    # Check the payment event stream before asking for permission.
    if incident.get("failure_type") == FailureType.PAYMENT_UNCERTAIN.value:
        latest_payment = _latest_payment_event(api, incident)

        if latest_payment is None:
            return _record(
                incident_id,
                action_name,
                "needs_attention",
                "needs_attention",
                "No payment event exists to act on. A real integration "
                "would query the payment provider.",
            )

        if (
            latest_payment.get("status_code") == 200
            and not latest_payment.get("error_message")
        ):
            return _record(
                incident_id,
                action_name,
                "needs_attention",
                "needs_attention",
                "The latest payment event is successful. No automatic "
                "payment operation was performed. A real integration "
                "would query the payment provider.",
            )

        # A failed payment event is not permission to retry.
        # The backend's automatic-payment rule remains final.

    while True:
        attempts = api.get_recovery_attempts(incident_id)
        attempt_number = len(attempts) + 1

        auto_attempts = sum(
            1 for attempt in attempts if attempt.get("automatic")
        )

        if auto_attempts >= MAX_AUTO_ATTEMPTS:
            return _record(
                incident_id,
                action_name,
                "retry_limit_reached",
                "needs_attention",
                "The three automatic recovery attempts have been used.",
            )

        idempotency_key = build_idempotency_key(
            incident["order_id"],
            action_type,
            attempt_number,
        )

        # Explicit runner pre-flight check. The coordinator checks again
        # immediately before execution to protect against changed state.
        try:
            preflight = api.check_recovery(
                incident_id,
                {
                    "action_type": action_name,
                    "attempt_number": attempt_number,
                    "automatic": True,
                    "idempotency_key": idempotency_key,
                },
            )
        except RecoveryAPIError as exc:
            return _error_record(incident_id, action_name, exc)

        if preflight.get("duplicate"):
            existing = preflight.get("action") or {}

            return _record(
                incident_id,
                action_name,
                existing.get("result", "duplicate"),
                "needs_attention",
                "This recovery attempt was already recorded. "
                "The operation was not repeated.",
            )

        if not preflight.get("allowed"):
            return _record(
                incident_id,
                action_name,
                "blocked",
                "needs_attention",
                "Backend pre-flight did not allow recovery.",
            )

        if preflight.get("next_attempt_number") != attempt_number:
            return _record(
                incident_id,
                action_name,
                "blocked",
                "needs_attention",
                "The backend attempt number changed. No operation was run.",
            )

        operation_result = None

        def operation(_downstream_key: str) -> dict:
            nonlocal operation_result

            operation_result = simulated_operation(
                api,
                incident,
                action_type,
                attempt_number,
            )

            return operation_result

        def verify(result: Any) -> bool:
            if not isinstance(result, dict):
                return False

            return verify_simulated_recovery(
                api,
                incident,
                result["since"],
            )

        try:
            outcome = coordinate_recovery(
                api,
                incident_id,
                operation,
                action_type=action_type,
                automatic=True,
                verify=verify,
                idempotency_key=idempotency_key,
                max_attempts=3,
                has_resolution=bool(resolution),
            )
        except RecoveryAPIError as exc:
            return _error_record(incident_id, action_name, exc)
        except (httpx.RequestError, TimeoutError, ConnectionError) as exc:
            return _record(
                incident_id,
                action_name,
                "needs_attention",
                "needs_attention",
                f"Backend or operation connection failed: {exc}. "
                "The runner stopped to avoid an unsafe repeat.",
            )
        except ValueError as exc:
            return _record(
                incident_id,
                action_name,
                "blocked",
                "needs_attention",
                str(exc),
            )
        except RuntimeError as exc:
            return _record(
                incident_id,
                action_name,
                "needs_attention",
                "needs_attention",
                str(exc),
            )

        recorded_action = outcome.get("action") or {}
        recorded_incident = outcome.get("incident") or {}

        if outcome.get("needs_attention"):
            return _record(
                incident_id,
                action_name,
                "needs_attention",
                recorded_incident.get("status", "recovering"),
                outcome.get("reason", "Recovery requires manual attention."),
            )

        if outcome.get("duplicate"):
            return _record(
                incident_id,
                action_name,
                recorded_action.get("result", "duplicate"),
                recorded_incident.get("status", "unknown"),
                "The backend reported an existing recovery attempt.",
            )

        if (
            recorded_action.get("result") == "success"
            and recorded_action.get("verified")
        ):
            return _record(
                incident_id,
                action_name,
                "success",
                recorded_incident.get("status", "resolved"),
                "Simulated event was successful and verification passed.",
            )

        if recorded_action.get("result") == "failed":
            if recorded_incident.get("status") == "escalated":
                return _record(
                    incident_id,
                    action_name,
                    "failed",
                    "escalated",
                    "The backend escalated the incident after the "
                    "automatic retry limit.",
                )

            # A failed attempt can be followed by another attempt.
            # The next loop checks permission and the backend limit again.
            continue

        return _record(
            incident_id,
            action_name,
            recorded_action.get("result", "unknown"),
            recorded_incident.get("status", "needs_attention"),
            "Recovery ended without a confirmed verified result.",
        )


def run_recovery_once(base_url: str) -> list[dict]:
    """Process diagnosed incidents once and return one record per incident."""

    results = []

    with httpx.Client(base_url=base_url, timeout=10.0) as client:
        api = RecoveryAPIClient(client)

        incidents = api.list_diagnosed_incidents()

        for incident in incidents:
            if incident.get("status") != "diagnosed":
                continue

            incident_id = incident["incident_id"]

            try:
                result = _run_incident(api, incident)
            except RecoveryAPIError as exc:
                result = _error_record(
                    incident_id,
                    "unknown",
                    exc,
                )
            except (httpx.RequestError, TimeoutError, ConnectionError) as exc:
                result = _record(
                    incident_id,
                    "unknown",
                    "needs_attention",
                    "needs_attention",
                    f"Could not process incident: {exc}",
                )

            results.append(result)

            print(
                f"{result['incident_id']}: "
                f"action={result['action']}, "
                f"result={result['result']}, "
                f"status={result['final_status']} — "
                f"{result['reason']}"
            )

    return results


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Run one OrderFlow Sentinel automatic recovery cycle."
    )
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:8000",
        help="Backend API base URL",
    )
    args = parser.parse_args()

    run_recovery_once(args.base_url)
