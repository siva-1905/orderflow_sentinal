
"""Helpers for generating stable recovery idempotency keys."""

from contracts.enums import RecoveryAction


def build_idempotency_key(
    order_id: str,
    action_type: RecoveryAction,
    attempt_number: int,
) -> str:
    """Build a unique key for one backend recovery attempt."""

    if not order_id:
        raise ValueError("order_id is required")

    if attempt_number < 1:
        raise ValueError("attempt_number must be at least 1")

    return f"{order_id}-{action_type.value}-{attempt_number}"


def build_payment_idempotency_key(order_id: str) -> str:
    """Build a stable key for one order's payment across all retries."""

    if not order_id:
        raise ValueError("order_id is required")

    return f"{order_id}-payment"
