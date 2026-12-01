

"""Coordinate downstream recovery execution and backend recording."""

from typing import Any, Callable, Optional

from contracts.enums import RecoveryAction, RecoveryResult
from contracts.models import RecoveryIn
from recovery.api_client import RecoveryAPIClient
from recovery.executor import execute_recovery


def coordinate_recovery(
    api: RecoveryAPIClient,
    incident_id: str,
    operation: Callable[[], Any],
    *,
    action_type: RecoveryAction,
    automatic: bool,
    verify: Callable[[Any], bool],
    idempotency_key: Optional[str] = None,
    max_attempts: int = 3,
) -> dict:
    """Execute one recovery workflow and record its result."""

    incident = api.get_incident(incident_id)
    attempts = api.get_recovery_attempts(incident_id)

    # Prevent repeating a downstream operation for an existing attempt.
    if idempotency_key:
        for existing_attempt in attempts:
            if existing_attempt.get("idempotency_key") == idempotency_key:
                return {
                    "duplicate": True,
                    "action": existing_attempt,
                    "incident": incident,
                }

    # Get the next attempt number from the backend.
    attempt_number = len(attempts) + 1

    # Capture the actual downstream operation result.
    operation_result = None

    def tracked_operation():
        nonlocal operation_result
        operation_result = operation()
        return operation_result

    execution = execute_recovery(
        tracked_operation,
        action_type=action_type,
        automatic=automatic,
        attempt_number=attempt_number,
        idempotency_key=idempotency_key,
        max_attempts=max_attempts,
    )

    # Verify the actual operation result, not merely the incident.
    verified = False

    if execution.result == RecoveryResult.SUCCESS:
        try:
            verified = bool(verify(operation_result))
        except Exception:
            verified = False

    payload = RecoveryIn(
        action_type=execution.action_type,
        attempt_number=attempt_number,
        automatic=automatic,
        result=execution.result,
        verified=verified,
        idempotency_key=idempotency_key,
        notes=execution.notes,
    )

    return api.record_recovery(
        incident_id,
        payload.model_dump(mode="json"),
    )
