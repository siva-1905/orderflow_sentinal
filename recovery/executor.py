
"""Recovery executor for OrderFlow Sentinel."""

from typing import Callable, Optional, TypeVar

from contracts.enums import (
    FailureType,
    RecoveryAction,
    RecoveryResult,
)
from contracts.models import RecoveryIn
from recovery.retry import run_with_retry

T = TypeVar("T")


def execute_recovery(
    operation: Callable[[], T],
    *,
    action_type: RecoveryAction,
    automatic: bool,
    attempt_number: int = 1,
    idempotency_key: Optional[str] = None,
    failure_type: Optional[FailureType] = None,
    verify: Optional[Callable[[], bool]] = None,
    max_attempts: int = 3,
    wait_seconds: float = 1.0,
    max_wait_seconds: float = 8.0,
) -> RecoveryIn:
    """Execute a recovery operation safely."""

    if attempt_number < 1:
        raise ValueError("attempt_number must be at least 1")

    # Uncertain payments must never be recovered automatically.
    if failure_type == FailureType.PAYMENT_UNCERTAIN:
        if automatic:
            raise ValueError(
                "Uncertain payments cannot be recovered automatically."
            )

        # Manual retries and resubmissions require an idempotency key.
        if action_type in (
            RecoveryAction.RETRY,
            RecoveryAction.RESUBMIT,
        ) and not idempotency_key:
            raise ValueError(
                "An idempotency key is required for uncertain payments."
            )

    try:
        run_with_retry(
            operation,
            max_attempts=max_attempts,
            wait_seconds=wait_seconds,
            max_wait_seconds=max_wait_seconds,
        )

    except (TimeoutError, ConnectionError) as exc:
        return RecoveryIn(
            action_type=action_type,
            attempt_number=attempt_number,
            automatic=automatic,
            result=RecoveryResult.FAILED,
            verified=False,
            idempotency_key=idempotency_key,
            notes=f"Recovery operation failed: {exc}",
        )

    # Successful execution alone does not prove recovery.
    verified = verify() if verify else False

    return RecoveryIn(
        action_type=action_type,
        attempt_number=attempt_number,
        automatic=automatic,
        result=RecoveryResult.SUCCESS,
        verified=verified,
        idempotency_key=idempotency_key,
        notes="Recovery operation completed successfully.",
    )
