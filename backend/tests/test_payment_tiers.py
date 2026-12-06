from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def new_payment(number: int) -> str:
    response = client.post(
        "/incidents",
        json={
            "order_id": f"ORD-{number}",
            "category": "api_error",
            "failure_type": "payment_uncertain",
            "failing_service": "payment",
            "evidence": ["timeout"],
        },
    )
    assert response.status_code == 201
    return response.json()["incident_id"]


def diagnose(incident_id: str, risk: str) -> str:
    response = client.post(
        f"/incidents/{incident_id}/diagnosis",
        json={
            "root_cause": "payment timeout",
            "confidence": 0.9,
            "evidence": [],
            "risk_level": risk,
            "recommended_action": "retry",
        },
    )
    assert response.status_code == 200
    return response.json()["status"]


def recover(incident_id: str, key: str, automatic: bool):
    return client.post(
        f"/incidents/{incident_id}/recovery",
        json={
            "action_type": "retry",
            "attempt_number": 1,
            "automatic": automatic,
            "result": "success",
            "verified": True,
            "idempotency_key": key,
        },
    )


def human_fix(incident_id: str, order_id: str) -> None:
    approve = client.post(
        f"/incidents/{incident_id}/approval",
        json={"decision": "approve", "operator": "tester"},
    )
    assert approve.status_code == 200
    assert recover(incident_id, f"pay-{order_id}", automatic=False).status_code == 200


def resolve_by_human(number: int, risk: str) -> str:
    """Create, diagnose and fix one payment by hand. Returns the status after diagnosis."""
    incident_id = new_payment(number)
    status = diagnose(incident_id, risk)
    human_fix(incident_id, f"ORD-{number}")
    return status


def test_low_payment_waits_once_then_is_automatic():
    assert resolve_by_human(9001, "low") == "awaiting_approval"
    second = new_payment(9002)
    assert diagnose(second, "low") == "diagnosed"
    assert recover(second, "pay-ORD-9002", automatic=True).status_code == 200
    assert client.get(f"/incidents/{second}").json()["status"] == "resolved"


def test_medium_needs_three_human_resolutions():
    for number in (9101, 9102, 9103):
        assert resolve_by_human(number, "medium") == "awaiting_approval"
    assert diagnose(new_payment(9104), "medium") == "diagnosed"


def test_high_always_waits_for_a_person():
    for number in (9201, 9202):
        assert resolve_by_human(number, "high") == "awaiting_approval"
    assert diagnose(new_payment(9203), "high") == "awaiting_approval"


def test_low_resolution_does_not_unlock_medium():
    resolve_by_human(9301, "low")
    assert diagnose(new_payment(9302), "medium") == "awaiting_approval"


def test_automatic_recovery_of_high_risk_payment_is_refused():
    incident_id = new_payment(9401)
    assert diagnose(incident_id, "high") == "awaiting_approval"
    client.post(f"/incidents/{incident_id}/approval", json={"decision": "approve", "operator": "tester"})
    refused = recover(incident_id, "pay-ORD-9401", automatic=True)
    assert refused.status_code == 403
    assert refused.json()["code"] == "auto_recovery_not_allowed"


def test_an_order_is_never_recovered_twice():
    resolve_by_human(9501, "low")
    again = new_payment(9501)
    assert diagnose(again, "low") == "diagnosed"
    refused = recover(again, "pay-ORD-9501-b", automatic=True)
    assert refused.status_code == 409
    assert refused.json()["code"] == "payment_already_recovered"


def test_human_payment_fix_is_recorded_in_the_audit_log():
    incident_id = new_payment(9601)
    diagnose(incident_id, "high")
    human_fix(incident_id, "ORD-9601")
    actions = [e["action"] for e in client.get(f"/incidents/{incident_id}/audit").json()]
    assert "payment_resolution_recorded" in actions