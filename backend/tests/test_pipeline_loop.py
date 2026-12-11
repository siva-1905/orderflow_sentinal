from fastapi.testclient import TestClient

from backend.app.main import app
from detection.run_demo import DEFAULT_FILE, load_events
from pipeline.loop import detect_step, recover_step

client = TestClient(app)


def make(order, failure_type="gateway_timeout", service="provisioning"):
    response = client.post(
        "/incidents",
        json={
            "order_id": order,
            "category": "api_error",
            "failure_type": failure_type,
            "failing_service": service,
            "evidence": ["test"],
        },
    )
    return response.json()["incident_id"]


def diagnose(incident_id, risk):
    return client.post(
        f"/incidents/{incident_id}/diagnosis",
        json={
            "root_cause": "test cause",
            "confidence": 0.9,
            "evidence": [],
            "risk_level": risk,
            "recommended_action": "test action",
        },
    ).json()


def status_of(incident_id):
    return client.get(f"/incidents/{incident_id}").json()["status"]


def test_detection_creates_incidents_once():
    events = load_events(DEFAULT_FILE)
    assert len(detect_step(client, events)) == 6
    assert detect_step(client, events) == []


def test_diagnosed_incident_is_recovered_automatically():
    incident_id = make("ORD-8001")
    diagnose(incident_id, "medium")
    recover_step(client)
    assert status_of(incident_id) == "resolved"


def test_high_risk_waiting_for_a_person_is_left_alone():
    incident_id = make("ORD-8002")
    assert diagnose(incident_id, "high")["status"] == "awaiting_approval"
    recover_step(client)
    assert status_of(incident_id) == "awaiting_approval"
    assert client.get(f"/incidents/{incident_id}/recovery").json() == []


def test_uncertain_payment_is_never_recovered_automatically():
    incident_id = make("ORD-8003", "payment_uncertain", "payment")
    diagnose(incident_id, "low")
    recover_step(client)
    assert status_of(incident_id) == "awaiting_approval"  # the loop leaves it for a person


def test_repeated_high_risk_failure_is_recovered_without_a_person():
    first = make("ORD-8004")
    diagnose(first, "high")
    client.post(
        f"/incidents/{first}/approval",
        json={"decision": "approve", "operator": "sharani", "notes": "ok"},
    )
    client.post(
        f"/incidents/{first}/recovery",
        json={
            "action_type": "retry",
            "attempt_number": 1,
            "automatic": False,
            "result": "success",
            "verified": True,
            "notes": "fixed by hand",
        },
    )
    second = make("ORD-8005")
    assert diagnose(second, "high")["status"] == "diagnosed"
    recover_step(client)
    assert status_of(second) == "resolved"