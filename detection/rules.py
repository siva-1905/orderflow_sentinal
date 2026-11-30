"""Detection rules for OrderFlow Sentinel (Safaa S: monitoring and failure detection).

Pure functions: an OrderEvent goes in, a Classification (or None) comes out.
Nothing here talks to the backend, so every rule is easy to test.

The numbers below are starting values. Change them here once the mentor
confirms the real thresholds.
"""
from dataclasses import dataclass
from typing import Optional

from contracts.enums import FailureCategory, FailureType, Service
from contracts.models import OrderEvent

# ---- Thresholds (ask the mentor, then adjust) ----
SLOW_RESPONSE_MS = 5000       # a successful reply slower than this is flagged
TIMEOUT_MS = 10000            # no status code and slower than this = timeout
REPEATED_FAILURE_COUNT = 3    # same service failing this many times for one order


@dataclass
class Classification:
    category: FailureCategory
    failure_type: FailureType
    reason: str


def classify_event(event: OrderEvent) -> Optional[Classification]:
    """Return a Classification if the event is a failure, otherwise None."""
    code = event.status_code

    is_timeout = code in (408, 504) or (code is None and event.latency_ms >= TIMEOUT_MS)

    # Safety rule: a payment timeout may still have charged the customer,
    # so it must never be treated as a plain retryable timeout.
    if event.service == Service.PAYMENT and is_timeout:
        return Classification(
            FailureCategory.API_ERROR,
            FailureType.PAYMENT_UNCERTAIN,
            "payment timed out; charge outcome unknown, do not retry automatically",
        )

    if code == 504:
        return Classification(
            FailureCategory.API_ERROR, FailureType.GATEWAY_TIMEOUT, "HTTP 504 gateway timeout"
        )
    if code == 408 or (code is None and is_timeout):
        return Classification(
            FailureCategory.API_ERROR, FailureType.REQUEST_TIMEOUT, "request timed out"
        )
    if code == 429:
        return Classification(
            FailureCategory.API_ERROR, FailureType.RATE_LIMITED, "HTTP 429 rate limited"
        )
    if code in (401, 403):
        return Classification(
            FailureCategory.API_ERROR, FailureType.AUTH_ERROR, f"HTTP {code} authentication error"
        )
    if code is not None and 500 <= code <= 599:
        return Classification(
            FailureCategory.API_ERROR, FailureType.SERVER_ERROR, f"HTTP {code} server error"
        )
    if code in (400, 422):
        return Classification(
            FailureCategory.ORDER_REJECTION, FailureType.VALIDATION_REJECT, f"HTTP {code} validation rejected"
        )
    if code == 409:
        return Classification(
            FailureCategory.ORDER_REJECTION, FailureType.DUPLICATE_CONFLICT, "HTTP 409 duplicate or conflict"
        )
    if code is not None and 400 <= code <= 499:
        return Classification(
            FailureCategory.ORDER_REJECTION, FailureType.BUSINESS_REJECT, f"HTTP {code} business rule reject"
        )

    # Successful but slow.
    if event.latency_ms > SLOW_RESPONSE_MS:
        return Classification(
            FailureCategory.API_ERROR,
            FailureType.REQUEST_TIMEOUT,
            f"slow response: {event.latency_ms} ms (limit {SLOW_RESPONSE_MS} ms)",
        )

    return None