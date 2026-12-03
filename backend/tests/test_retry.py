
import pytest

from recovery.retry import run_with_retry


def test_successful_operation_returns_result():
    result = run_with_retry(
        lambda: "success",
        wait_seconds=0,
    )

    assert result == "success"


def test_temporary_failure_is_retried():
    attempts = 0

    def operation():
        nonlocal attempts
        attempts += 1

        if attempts < 3:
            raise TimeoutError("Temporary timeout")

        return "recovered"

    result = run_with_retry(
        operation,
        max_attempts=3,
        wait_seconds=0,
    )

    assert result == "recovered"
    assert attempts == 3


def test_all_attempts_fail():
    attempts = 0

    def operation():
        nonlocal attempts
        attempts += 1
        raise ConnectionError("Service unavailable")

    with pytest.raises(ConnectionError):
        run_with_retry(
            operation,
            max_attempts=3,
            wait_seconds=0,
        )

    assert attempts == 3


def test_non_retryable_error_is_not_retried():
    attempts = 0

    def operation():
        nonlocal attempts
        attempts += 1
        raise ValueError("Invalid operation")

    with pytest.raises(ValueError):
        run_with_retry(
            operation,
            max_attempts=3,
            wait_seconds=0,
        )

    assert attempts == 1


def test_exponential_backoff_delays():
    attempts = 0
    recorded_delays = []

    def operation():
        nonlocal attempts
        attempts += 1

        if attempts < 3:
            raise TimeoutError("Temporary timeout")

        return "recovered"

    result = run_with_retry(
        operation,
        max_attempts=3,
        wait_seconds=1,
        max_wait_seconds=8,
        sleep=recorded_delays.append,
    )

    assert result == "recovered"
    assert attempts == 3
    assert recorded_delays == [1, 2]
