from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def new_incident(order, failure_type="gateway_timeout", service="provisioning"):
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
    )


def approve(incident_id):
    return client.post(
        f"/incidents/{incident_id}/approval",
        json={"decision": "approve", "operator": "sharani", "notes": "ok"},
    )


def recover(incident_id, number, automatic, verified=False, notes=None):
    return client.post(
        f"/incidents/{incident_id}/recovery",
        json={
            "action_type": "retry",
            "attempt_number": number,
            "automatic": automatic,
            "result": "success",
            "verified": verified,
            "notes": notes,
        },
    )


def test_second_high_risk_failure_is_handled_automatically():
    first = new_incident("ORD-7001")
    assert diagnose(first, "high").json()["status"] == "awaiting_approval"
    assert approve(first).json()["status"] == "recovering"
    assert recover(first, 1, automatic=False, notes="restarted the gateway").status_code == 200
    assert client.post(f"/incidents/{first}/recovery/1/verify").status_code == 200
    learned = client.get(f"/incidents/{first}/audit").json()
    assert any(e["action"] == "resolution_learned" for e in learned)

    second = new_incident("ORD-7002")
    assert diagnose(second, "high").json()["status"] == "diagnosed"
    assert recover(second, 1, automatic=True).status_code == 200
    trail = client.get(f"/incidents/{second}/audit").json()
    assert any("recorded resolution" in e["detail"] for e in trail)


def test_a_different_failure_is_not_matched():
    first = new_incident("ORD-7101")
    diagnose(first, "high")
    approve(first)
    recover(first, 1, automatic=False, verified=True)

    other = new_incident("ORD-7102", failure_type="server_error")
    assert diagnose(other, "high").json()["status"] == "awaiting_approval"


def test_low_and_medium_fixes_are_not_learned():
    medium = new_incident("ORD-7201")
    assert diagnose(medium, "medium").json()["status"] == "diagnosed"
    assert recover(medium, 1, automatic=True, verified=True).status_code == 200

    high = new_incident("ORD-7202")
    assert diagnose(high, "high").json()["status"] == "awaiting_approval"

def test_verified_at_record_time_also_learns():
    first = new_incident("ORD-7301")
    diagnose(first, "high")
    approve(first)
    assert recover(first, 1, automatic=False, verified=True).status_code == 200

    second = new_incident("ORD-7302")
    assert diagnose(second, "high").json()["status"] == "diagnosed"

def test_repeated_uncertain_payment_is_automatic_only_after_a_human_fix():
    first = new_incident("ORD-7501", "payment_uncertain", "payment")
    assert diagnose(first, "high").json()["status"] == "awaiting_approval"
    approve(first)
    human = client.post(
        f"/incidents/{first}/recovery",
        json={
            "action_type": "retry",
            "attempt_number": 1,
            "automatic": False,
            "result": "success",
            "verified": True,
            "idempotency_key": "pay-ORD-7501",
            "notes": "checked the charge with the bank",
        },
    )
    assert human.status_code == 200

    second = new_incident("ORD-7502", "payment_uncertain", "payment")
    assert diagnose(second, "high").json()["status"] == "diagnosed"
    auto = client.post(
        f"/incidents/{second}/recovery",
        json={
            "action_type": "retry",
            "attempt_number": 1,
            "automatic": True,
            "result": "success",
            "verified": True,
            "idempotency_key": "pay-ORD-7502",
        },
    )
    assert auto.status_code == 200