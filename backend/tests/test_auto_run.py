
import pytest

from contracts.enums import FailureType
from recovery.api_client import RecoveryAPIError
from recovery import auto_run
from datetime import datetime, timezone


class FakeAPI:
    def __init__(self):
        self.attempts = []
        self.events = []
        self.check_calls = 0

    def get_resolution(self, incident_id):
        return None

    def get_recovery_attempts(self, incident_id):
        return list(self.attempts)

    def check_recovery(self, incident_id, payload):
        self.check_calls += 1
        return {
            "allowed": True,
            "duplicate": False,
            "next_attempt_number": len(self.attempts) + 1,
        }

    def get_events(self, order_id, service=None):
        return [
            event for event in self.events
            if event["order_id"] == order_id
            and (service is None or event["service"] == service)
        ]

    def post_event(self, event):
        if not any(
            existing["event_id"] == event["event_id"]
            for existing in self.events
        ):
            self.events.append(event)

        return {"stored": event["event_id"]}


@pytest.fixture
def incident():
    return {
        "incident_id": "INC-0001",
        "order_id": "ORD-1025",
        "failure_type": "gateway_timeout",
        "failing_service": "provisioning",
        "risk_level": "low",
        "status": "diagnosed",
    }


def test_runner_returns_verified_success(monkeypatch, incident):
    api = FakeAPI()

    def fake_coordinator(
        api,
        incident_id,
        operation,
        **kwargs,
    ):
        operation("test-key")
        verified = kwargs["verify"](
            {"since": datetime.now(timezone.utc)}
        )

        action = {
            "result": "success",
            "verified": verified,
            "attempt_number": 1,
        }
        updated_incident = {
            **incident,
            "status": "resolved" if verified else "recovering",
        }

        return {
            "duplicate": False,
            "needs_attention": not verified,
            "action": action,
            "incident": updated_incident,
        }

    monkeypatch.setattr(
        auto_run,
        "coordinate_recovery",
        fake_coordinator,
    )

    result = auto_run._run_incident(api, incident)

    assert result["result"] == "success"
    assert result["final_status"] == "resolved"
    assert len(api.events) == 1


def test_runner_stops_after_failed_verification(monkeypatch, incident):
    api = FakeAPI()
    coordinator_calls = []

    def fake_coordinator(api, incident_id, operation, **kwargs):
        coordinator_calls.append(incident_id)
        operation("test-key")

        return {
            "duplicate": False,
            "needs_attention": True,
            "reason": "Verification failed.",
            "action": {
                "result": "success",
                "verified": False,
                "attempt_number": 1,
            },
            "incident": {
                **incident,
                "status": "recovering",
            },
        }

    monkeypatch.setattr(
        auto_run,
        "coordinate_recovery",
        fake_coordinator,
    )
    monkeypatch.setattr(
        auto_run,
        "verify_simulated_recovery",
        lambda api, incident, since: False,
    )

    result = auto_run._run_incident(api, incident)

    assert result["result"] == "needs_attention"
    assert result["final_status"] == "recovering"
    assert len(coordinator_calls) == 1
    assert len(api.events) == 1


def test_uncertain_payment_without_event_needs_attention(incident):
    api = FakeAPI()
    incident["failure_type"] = FailureType.PAYMENT_UNCERTAIN.value
    incident["failing_service"] = "payment"

    result = auto_run._run_incident(api, incident)

    assert result["action"] == "skip"
    assert result["result"] == "needs_attention"
    assert result["final_status"] == "needs_attention"
    assert "Manual review is required" in result["reason"]
    assert api.check_calls == 0
    assert api.events == []


@pytest.mark.parametrize("status_code", [403, 404, 409])
def test_backend_errors_are_final(
    monkeypatch,
    incident,
    status_code,
):
    api = FakeAPI()

    def refuse_recovery(incident_id, payload):
        raise RecoveryAPIError(
            status_code,
            "recovery_refused",
            "Recovery refused by backend.",
        )

    api.check_recovery = refuse_recovery

    coordinator_calls = []

    monkeypatch.setattr(
        auto_run,
        "coordinate_recovery",
        lambda *args, **kwargs: coordinator_calls.append(True),
    )

    result = auto_run._run_incident(api, incident)

    assert result["result"] == "blocked"
    assert result["final_status"] == "needs_attention"
    assert coordinator_calls == []


def test_runner_respects_three_automatic_attempts(
    monkeypatch,
    incident,
):
    api = FakeAPI()
    coordinator_calls = []

    def fake_coordinator(api, incident_id, operation, **kwargs):
        coordinator_calls.append(incident_id)

        attempt_number = len(api.attempts) + 1

        api.attempts.append({
            "attempt_number": attempt_number,
            "automatic": True,
            "result": "failed",
            "verified": False,
        })

        return {
            "duplicate": False,
            "needs_attention": False,
            "action": {
                "attempt_number": attempt_number,
                "result": "failed",
                "verified": False,
            },
            "incident": {
                **incident,
                "status": (
                    "escalated"
                    if attempt_number == 3
                    else "recovering"
                ),
            },
        }

    monkeypatch.setattr(
        auto_run,
        "coordinate_recovery",
        fake_coordinator,
    )

    result = auto_run._run_incident(api, incident)

    assert len(coordinator_calls) == 3
    assert len(api.attempts) == 3
    assert result["result"] == "failed"
    assert result["final_status"] == "escalated"
