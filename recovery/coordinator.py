
"""Coordinate downstream recovery execution and backend recording."""

import httpx

from typing import Any, Callable, Optional

from contracts.enums import (
    FailureType,
    RecoveryAction,
    RecoveryResult,
    RiskLevel,
)
from contracts.models import RecoveryIn
from recovery.api_client import RecoveryAPIClient, RecoveryAPIError
from recovery.executor import execute_recovery
from recovery.idempotency import (
    build_idempotency_key,
    build_payment_idempotency_key,
)


def coordinate_recovery(
    api: RecoveryAPIClient,
    incident_id: str,
    operation: Callable[[str], Any],
    *,
    action_type: RecoveryAction,
    automatic: bool,
    verify: Callable[[Any], bool],
    idempotency_key: Optional[str] = None,
    max_attempts: int = 3,
    has_resolution: bool = False,
) -> dict:
    """Execute one recovery workflow and record its result."""

    incident = api.get_incident(incident_id)
    attempts = api.get_recovery_attempts(incident_id)

    failure_type = FailureType(incident["failure_type"])
    risk_level = (
        RiskLevel(incident["risk_level"])
        if incident.get("risk_level") is not None
        else None
    )

    # Automatic recovery supports LOW and MEDIUM risk.
    # HIGH risk requires a previously recorded human resolution.
    # Uncertain payments are never recovered automatically.
    if automatic:
        if failure_type == FailureType.PAYMENT_UNCERTAIN:
            raise ValueError(
                "Uncertain payments cannot be recovered automatically."
            )

        if risk_level not in (RiskLevel.LOW, RiskLevel.MEDIUM):
            if not (
                risk_level == RiskLevel.HIGH
                and has_resolution
            ):
                raise ValueError(
                    "Automatic recovery requires LOW or MEDIUM risk, "
                    "or a saved human resolution for HIGH risk."
                )

    # A successful but unverified attempt must never be rerun.
    unverified_success = next(
        (
            attempt
            for attempt in reversed(attempts)
            if attempt.get("result") == "success"
            and not attempt.get("verified", False)
        ),
        None,
    )

    if unverified_success is not None:
        return {
            "duplicate": False,
            "needs_attention": True,
            "reason": (
                "A previous recovery succeeded but remains unverified. "
                "Manual reconciliation is required; no operation was rerun."
            ),
            "action": unverified_success,
            "incident": incident,
        }

    # The backend determines the next attempt number.
    attempt_number = len(attempts) + 1

    # This key identifies one backend recovery attempt.
    attempt_key = idempotency_key or build_idempotency_key(
        order_id=incident["order_id"],
        action_type=action_type,
        attempt_number=attempt_number,
    )

    # Check permission before executing the downstream operation.
    preflight = api.check_recovery(
        incident_id,
        {
            "action_type": action_type.value,
            "attempt_number": attempt_number,
            "automatic": automatic,
            "idempotency_key": attempt_key,
        },
    )

    if preflight.get("duplicate"):
        existing_action = preflight.get("action", {})

        if (
            existing_action.get("result") == "success"
            and not existing_action.get("verified", False)
        ):
            return {
                "duplicate": True,
                "needs_attention": True,
                "reason": (
                    "The existing attempt succeeded but is unverified. "
                    "Manual reconciliation is required."
                ),
                "action": existing_action,
                "incident": incident,
            }

        return {
            "duplicate": True,
            "needs_attention": False,
            "action": existing_action,
            "incident": incident,
        }

    if not preflight.get("allowed"):
        raise RuntimeError(
            "Backend pre-flight did not allow this recovery attempt."
        )

    backend_next_attempt = preflight.get("next_attempt_number")

    if backend_next_attempt != attempt_number:
        raise RuntimeError(
            "Recovery attempt number changed during pre-flight. "
            "Refresh recovery attempts before trying again."
        )

    # Payment services receive a stable payment key, not the attempt key.
    downstream_key = (
        build_payment_idempotency_key(incident["order_id"])
        if failure_type == FailureType.PAYMENT_UNCERTAIN
        else attempt_key
    )

    operation_result = None

    def tracked_operation():
        nonlocal operation_result
        operation_result = operation(downstream_key)
        return operation_result

    def verify_result():
        return bool(verify(operation_result))

    execution = execute_recovery(
        tracked_operation,
        action_type=action_type,
        automatic=automatic,
        attempt_number=attempt_number,
        idempotency_key=attempt_key,
        failure_type=failure_type,
        verify=verify_result,
        max_attempts=max_attempts,
    )

    # Recording may fail after the downstream operation has run.
    # In that case, do not rerun the operation.
    try:
        recorded = api.record_recovery(
            incident_id,
            execution.model_dump(mode="json"),
        )
    except (RecoveryAPIError, httpx.RequestError) as exc:
        error_code = (
            exc.code
            if isinstance(exc, RecoveryAPIError)
            else "backend_connection_error"
        )

        return {
            "duplicate": False,
            "needs_attention": True,
            "reason": (
                "The recovery operation was attempted, but its backend "
                "record could not be confirmed. Manual reconciliation is "
                "required; do not rerun the operation."
            ),
            "operation_executed": True,
            "error_code": error_code,
            "error_message": str(exc),
            "execution": execution.model_dump(mode="json"),
            "incident": incident,
        }

    # A successful but unverified operation requires manual reconciliation.
    recorded_action = recorded.get("action", {})

    if (
        recorded_action.get("result") == "success"
        and not recorded_action.get("verified", False)
    ):
        recorded["needs_attention"] = True
        recorded["reason"] = (
            "Recovery operation succeeded but is not verified. "
            "Manual reconciliation is required; do not rerun the operation."
        )

    return recorded


def verify_recovery_attempt(
    api: RecoveryAPIClient,
    incident_id: str,
    attempt_number: int,
) -> dict:
    """Verify an existing successful, unverified recovery attempt.

    If already verified, incident and action are None; callers must check
    already_verified before accessing result["incident"]["status"].
    """

    if not incident_id:
        raise ValueError("incident_id is required")

    if attempt_number < 1:
        raise ValueError("attempt_number must be at least 1")

    try:
        return api.verify_recovery(incident_id, attempt_number)

    except RecoveryAPIError as exc:
        if (
            exc.status_code == 409
            and exc.code == "already_verified"
        ):
            return {
                "already_verified": True,
                "action": None,
                "incident": None,
            }

        # 404 and other 409 responses are final.
        # Do not retry verification for these errors.
        raise
