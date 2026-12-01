
"""Retry utilities for temporary recovery-operation failures."""

from typing import Callable, TypeVar

from tenacity import (
    Retrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_fixed,
)

T = TypeVar("T")


def run_with_retry(
    operation: Callable[[], T],
    *,
    max_attempts: int = 3,
    wait_seconds: float = 1.0,
    retry_on: tuple[type[Exception], ...] = (
        TimeoutError,
        ConnectionError,
    ),
) -> T:
    """
    Run an operation with retries for specified temporary exceptions.

    The operation is attempted at most max_attempts times.
    The final exception is raised if every attempt fails.
    """

    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1")

    if wait_seconds < 0:
        raise ValueError("wait_seconds cannot be negative")

    if not retry_on:
        raise ValueError("retry_on must contain at least one exception type")

    retryer = Retrying(
        stop=stop_after_attempt(max_attempts),
        wait=wait_fixed(wait_seconds),
        retry=retry_if_exception_type(retry_on),
        reraise=True,
    )

    return retryer(operation)
