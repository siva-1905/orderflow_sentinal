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


def human_fixes_high_risk_incident():
    first = new_incident("ORD-7401")
    client.post(
        f"/incidents/{first}/diagnosis",
        json={
            "root_cause": "test cause",
            "confidence": 0.9,
            "evidence": [],
            "risk_level": "high",
            "recommended_action": "test action",
        },
    )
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
            "notes": "restarted the gateway",
        },
    )
    return first


def test_resolutions_are_listed_after_a_human_fix():
    assert client.get("/resolutions").json() == []
    first = human_fixes_high_risk_incident()
    items = client.get("/resolutions").json()
    assert len(items) == 1
    assert items[0]["source_incident_id"] == first
    assert items[0]["notes"] == "restarted the gateway"


def test_matching_incident_gets_the_recorded_action():
    human_fixes_high_risk_incident()
    second = new_incident("ORD-7402")
    found = client.get(f"/incidents/{second}/resolution").json()
    assert found["action_type"] == "retry"
    assert found["notes"] == "restarted the gateway"


def test_different_failure_gets_null():
    human_fixes_high_risk_incident()
    other = new_incident("ORD-7403", failure_type="server_error")
    response = client.get(f"/incidents/{other}/resolution")
    assert response.status_code == 200
    assert response.json() is None


def test_unknown_incident_is_404():
    response = client.get("/incidents/INC-9999/resolution")
    assert response.status_code == 404