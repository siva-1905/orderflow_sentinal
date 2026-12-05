
"""Simulated downstream recovery operations.

All recovery action types currently map to the same simulated operation:
posting a successful event to the backend event stream. A real deployment
would replace this adapter with service-specific downstream integrations.
"""

from datetime import datetime, timedelta, timezone
from typing import Any

from contracts.enums import RecoveryAction


def simulated_operation(
    api: Any,
    incident: dict,
    action_type: RecoveryAction,
    attempt_number: int,
) -> dict:
    """Post one simulated successful event and return its details."""

    if attempt_number < 1:
        raise ValueError("attempt_number must be at least 1")

    # Capture the time before the simulated downstream operation.
    since = datetime.now(timezone.utc)

    # Ensure the event timestamp is strictly newer than "since".
    event_timestamp = max(
        datetime.now(timezone.utc),
        since + timedelta(microseconds=1),
    )

    # All action types use the same simulated operation for now.
    event = {
        "event_id": f"REC-{incident['incident_id']}-{attempt_number}",
        "order_id": incident["order_id"],
        "service": incident["failing_service"],
        "status_code": 200,
        "latency_ms": 200,
        "retry_count": attempt_number,
        "error_message": None,
        "timestamp": event_timestamp.isoformat(),
    }

    response = api.post_event(event)

    return {
        "event": event,
        "response": response,
        "since": since,
        "action_type": action_type.value,
    }


def verify_simulated_recovery(
    api: Any,
    incident: dict,
    since: datetime,
) -> bool:
    """Verify the newest event for this order and failing service."""

    events = api.get_events(
        incident["order_id"],
        service=incident["failing_service"],
    )

    if not events:
        return False

    # Backend returns events in ascending timestamp order.
    latest = events[-1]

    timestamp = latest.get("timestamp")
    if not timestamp:
        return False

    if isinstance(timestamp, str):
        timestamp = datetime.fromisoformat(
            timestamp.replace("Z", "+00:00")
        )

    if timestamp.tzinfo is None:
        return False

    return (
        timestamp > since
        and latest.get("status_code") == 200
        and latest.get("latency_ms", 5000) < 5000
    )
