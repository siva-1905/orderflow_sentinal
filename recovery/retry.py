
"""Retry utilities for temporary recovery-operation failures."""

import time
from typing import Callable, TypeVar

from tenacity import (
    Retrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

T = TypeVar("T")


def run_with_retry(
    operation: Callable[[], T],
    *,
    max_attempts: int = 3,
    wait_seconds: float = 1.0,
    max_wait_seconds: float = 8.0,
    retry_on: tuple[type[Exception], ...] = (
        TimeoutError,
        ConnectionError,
    ),
    sleep: Callable[[float], None] | None = None,
) -> T:
    """
    Run an operation with exponential backoff for temporary failures.

    By default, waits 1 second after the first failure, 2 seconds
    after the second, and so on, up to max_wait_seconds.

    The operation is attempted at most max_attempts times.
    The final exception is raised if every attempt fails.
    """

    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1")

    if wait_seconds < 0:
        raise ValueError("wait_seconds cannot be negative")

    if max_wait_seconds < 0:
        raise ValueError("max_wait_seconds cannot be negative")

    if max_wait_seconds < wait_seconds:
        raise ValueError(
            "max_wait_seconds cannot be less than wait_seconds"
        )

    if not retry_on:
        raise ValueError("retry_on must contain at least one exception type")

    retryer = Retrying(
        stop=stop_after_attempt(max_attempts),
        wait=wait_exponential(
            multiplier=wait_seconds,
            max=max_wait_seconds,
        ),
        retry=retry_if_exception_type(retry_on),
        sleep=sleep or time.sleep,
        reraise=True,
    )

    return retryer(operation)
