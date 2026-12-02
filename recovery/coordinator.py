
"""Coordinate downstream recovery execution and backend recording."""

from typing import Any, Callable, Optional

from contracts.enums import RecoveryAction
from recovery.api_client import RecoveryAPIClient
from recovery.executor import execute_recovery
from recovery.idempotency import build_idempotency_key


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
) -> dict:
    """Execute one recovery workflow and record its result."""

    incident = api.get_incident(incident_id)
    attempts = api.get_recovery_attempts(incident_id)

    # Get the next attempt number from the backend.
    attempt_number = len(attempts) + 1

    # Generate a key once, before any downstream retries.
    if not idempotency_key:
        idempotency_key = build_idempotency_key(
            order_id=incident["order_id"],
            action_type=action_type,
            attempt_number=attempt_number,
        )

    # Avoid repeating an operation for an existing attempt.
    for existing_attempt in attempts:
        if existing_attempt.get("idempotency_key") == idempotency_key:
            return {
                "duplicate": True,
                "action": existing_attempt,
                "incident": incident,
            }

    # Capture the actual downstream operation result.
    operation_result = None

    def tracked_operation():
        nonlocal operation_result
        operation_result = operation(idempotency_key)
        return operation_result

    # Verify the actual downstream result.
    def verify_result():
        return bool(verify(operation_result))

    execution = execute_recovery(
        tracked_operation,
        action_type=action_type,
        automatic=automatic,
        attempt_number=attempt_number,
        idempotency_key=idempotency_key,
        verify=verify_result,
        max_attempts=max_attempts,
    )

    return api.record_recovery(
        incident_id,
        execution.model_dump(mode="json"),
    )
