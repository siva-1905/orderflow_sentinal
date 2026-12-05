
import pytest

from datetime import datetime, timedelta, timezone

from contracts.enums import RecoveryAction
from recovery.simulated_ops import (
    simulated_operation,
    verify_simulated_recovery,
)


class FakeAPI:
    def __init__(self):
        self.events = []
        self.posted_events = []

    def post_event(self, event):
        self.posted_events.append(event)

        # Match the backend: repeated event IDs are ignored.
        if not any(
            existing["event_id"] == event["event_id"]
            for existing in self.events
        ):
            self.events.append(event)

        return {"stored": event["event_id"]}

    def get_events(self, order_id, service=None):
        return sorted(
            [
                event
                for event in self.events
                if event["order_id"] == order_id
                and (
                    service is None
                    or event["service"] == service
                )
            ],
            key=lambda event: (
                event["timestamp"],
                event["event_id"],
            ),
        )


@pytest.fixture
def incident():
    return {
        "incident_id": "INC-0001",
        "order_id": "ORD-1025",
        "failing_service": "provisioning",
    }


def test_simulated_operation_posts_successful_event(incident):
    api = FakeAPI()

    result = simulated_operation(
        api,
        incident,
        RecoveryAction.RETRY,
        attempt_number=1,
    )

    event = result["event"]

    assert event["event_id"] == "REC-INC-0001-1"
    assert event["order_id"] == "ORD-1025"
    assert event["service"] == "provisioning"
    assert event["status_code"] == 200
    assert event["latency_ms"] == 200
    assert event["retry_count"] == 1
    assert event["error_message"] is None

    assert result["response"]["stored"] == "REC-INC-0001-1"
    assert len(api.events) == 1


def test_verification_passes_for_new_successful_event(incident):
    api = FakeAPI()

    result = simulated_operation(
        api,
        incident,
        RecoveryAction.RETRY,
        attempt_number=1,
    )

    assert verify_simulated_recovery(
        api,
        incident,
        result["since"],
    ) is True


def test_verification_fails_when_latest_event_is_unsuccessful(
    incident,
):
    api = FakeAPI()
    since = datetime.now(timezone.utc)

    api.events.append(
        {
            "event_id": "EVT-FAILED",
            "order_id": incident["order_id"],
            "service": incident["failing_service"],
            "status_code": 503,
            "latency_ms": 200,
            "timestamp": (
                since + timedelta(seconds=1)
            ).isoformat(),
        }
    )

    assert verify_simulated_recovery(
        api,
        incident,
        since,
    ) is False


def test_verification_fails_when_latency_is_too_high(incident):
    api = FakeAPI()
    since = datetime.now(timezone.utc)

    api.events.append(
        {
            "event_id": "EVT-SLOW",
            "order_id": incident["order_id"],
            "service": incident["failing_service"],
            "status_code": 200,
            "latency_ms": 5000,
            "timestamp": (
                since + timedelta(seconds=1)
            ).isoformat(),
        }
    )

    assert verify_simulated_recovery(
        api,
        incident,
        since,
    ) is False


def test_repeated_event_id_is_harmless(incident):
    api = FakeAPI()

    first = simulated_operation(
        api,
        incident,
        RecoveryAction.RETRY,
        attempt_number=1,
    )

    second = simulated_operation(
        api,
        incident,
        RecoveryAction.RETRY,
        attempt_number=1,
    )

    assert first["event"]["event_id"] == second["event"]["event_id"]
    assert len(api.posted_events) == 2
    assert len(api.events) == 1


def test_verification_fails_when_no_matching_event_exists(incident):
    api = FakeAPI()
    since = datetime.now(timezone.utc)

    assert verify_simulated_recovery(
        api,
        incident,
        since,
    ) is False
