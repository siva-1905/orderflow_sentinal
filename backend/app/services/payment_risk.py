"""Automatic risk for an uncertain payment, from the order's own events.

Scenario table, highest matching risk wins, default low. Uses only data we have.
"""

from datetime import datetime
from typing import Any, Dict, List, Tuple

from contracts.enums import RiskLevel

HIGH_WORDS = ("duplicate", "double charge", "mismatch")
PENDING_WORDS = ("pending", "processing")


def _time(value) -> datetime:
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def _service(event) -> str:
    value = event.get("service")
    return str(getattr(value, "value", value))


def _failed(event) -> bool:
    status = event.get("status_code")
    return status is None or status >= 400 or bool(event.get("error_message"))


def classify_payment_risk_from_events(
    events: List[Dict[str, Any]],
) -> Tuple[RiskLevel, List[str]]:
    """events: every event of one order, as returned by GET /events."""
    ordered = sorted(events, key=lambda e: _time(e["timestamp"]))
    failures = [e for e in ordered if _service(e) == "payment" and _failed(e)]
    if not failures:
        return RiskLevel.LOW, ["no failed payment event found"]

    latest = failures[-1]
    earlier = len(failures) - 1
    text = (latest.get("error_message") or "").lower()
    moved_on = any(
        _service(e) == "provisioning" and _time(e["timestamp"]) > _time(latest["timestamp"])
        for e in ordered
    )

    high = []
    if any(word in text for word in HIGH_WORDS):
        high.append("error mentions a duplicate charge or an amount mismatch")
    if earlier >= 2:
        high.append("third or later failure on this order")
    if moved_on:
        high.append("order moved on to provisioning while the payment is unconfirmed")
    if high:
        return RiskLevel.HIGH, high

    medium = []
    if earlier == 1:
        medium.append("second payment failure on this order")
    if any(word in text for word in PENDING_WORDS):
        medium.append("gateway reports the payment as pending")
    if (latest.get("retry_count") or 0) >= 1:
        medium.append("a retry was already sent")
    if medium:
        return RiskLevel.MEDIUM, medium

    return RiskLevel.LOW, ["first failure with no other warning sign"]