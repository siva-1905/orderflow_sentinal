
import pytest

from contracts.enums import FailureType, RecoveryAction, RecoveryResult
from contracts.models import RecoveryIn
from recovery.executor import execute_recovery
from recovery.idempotency import build_idempotency_key


def test_successful_recovery_returns_success():
    result = execute_recovery(
        operation=lambda: "completed",
        action_type=RecoveryAction.RETRY,
        automatic=True,
    )

    assert isinstance(result, RecoveryIn)
    assert result.action_type == RecoveryAction.RETRY
    assert result.attempt_number == 1
    assert result.automatic is True
    assert result.result == RecoveryResult.SUCCESS
    assert result.verified is False


def test_successful_recovery_with_verification():
    result = execute_recovery(
        operation=lambda: "completed",
        action_type=RecoveryAction.RETRY,
        automatic=True,
        verify=lambda: True,
    )

    assert result.result == RecoveryResult.SUCCESS
    assert result.verified is True


def test_failed_recovery_returns_failed():
    def operation():
        raise TimeoutError("Temporary downstream failure")

    result = execute_recovery(
        operation=operation,
        action_type=RecoveryAction.RETRY,
        automatic=True,
    )

    assert result.result == RecoveryResult.FAILED
    assert result.verified is False


def test_programming_errors_are_not_swallowed():
    def operation():
        raise ValueError("Programming or validation error")

    with pytest.raises(ValueError, match="Programming or validation error"):
        execute_recovery(
            operation=operation,
            action_type=RecoveryAction.RETRY,
            automatic=True,
        )


def test_recovery_preserves_idempotency_key():
    result = execute_recovery(
        operation=lambda: "completed",
        action_type=RecoveryAction.RESUBMIT,
        automatic=False,
        idempotency_key="order-1025-key",
    )

    assert result.idempotency_key == "order-1025-key"


def test_attempt_number_is_preserved():
    result = execute_recovery(
        operation=lambda: "completed",
        action_type=RecoveryAction.RETRY,
        automatic=True,
        attempt_number=2,
    )

    assert result.attempt_number == 2


def test_uncertain_payment_cannot_be_retried_automatically():
    calls = 0

    def operation():
        nonlocal calls
        calls += 1

    with pytest.raises(ValueError):
        execute_recovery(
            operation=operation,
            action_type=RecoveryAction.RETRY,
            automatic=True,
            failure_type=FailureType.PAYMENT_UNCERTAIN,
        )

    assert calls == 0


def test_uncertain_payment_manual_resubmit_requires_key():
    calls = 0

    def operation():
        nonlocal calls
        calls += 1

    with pytest.raises(ValueError):
        execute_recovery(
            operation=operation,
            action_type=RecoveryAction.RESUBMIT,
            automatic=False,
            failure_type=FailureType.PAYMENT_UNCERTAIN,
        )

    assert calls == 0


def test_build_idempotency_key():
    key = build_idempotency_key(
        order_id="ORD-1025",
        action_type=RecoveryAction.RETRY,
        attempt_number=1,
    )

    assert key == "ORD-1025-retry-1"
