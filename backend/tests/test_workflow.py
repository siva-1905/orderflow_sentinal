from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def new_incident() -> str:
    client.post("/dev/seed")
    response = client.post(
        "/incidents",
        json={
            "order_id": "ORD-2001",
            "category": "api_error",
            "failure_type": "gateway_timeout",
            "failing_service": "provisioning",
            "evidence": ["HTTP 504"],
        },
    )
    return response.json()["incident_id"]


def diagnosis(risk: str) -> dict:
    return {
        "root_cause": "Provisioning gateway timeout",
        "confidence": 0.9,
        "evidence": ["no response within 30s"],
        "risk_level": risk,
        "recommended_action": "Retry with backoff",
    }


def test_low_risk_diagnosis_moves_to_diagnosed():
    incident_id = new_incident()
    response = client.post(f"/incidents/{incident_id}/diagnosis", json=diagnosis("low"))
    body = response.json()
    assert response.status_code == 200
    assert body["status"] == "diagnosed"
    assert body["version"] == 2
    assert "no response within 30s" in body["evidence"]


def test_medium_risk_is_diagnosed_automatically():
    incident_id = new_incident()
    body = client.post(f"/incidents/{incident_id}/diagnosis", json=diagnosis("medium")).json()
    assert body["status"] == "diagnosed"


def test_high_risk_first_time_awaits_approval():
    incident_id = new_incident()
    body = client.post(f"/incidents/{incident_id}/diagnosis", json=diagnosis("high")).json()
    assert body["status"] == "awaiting_approval"


def test_cannot_diagnose_twice():
    incident_id = new_incident()
    client.post(f"/incidents/{incident_id}/diagnosis", json=diagnosis("low"))
    response = client.post(f"/incidents/{incident_id}/diagnosis", json=diagnosis("low"))
    assert response.status_code == 409
    assert response.json()["code"] == "illegal_transition"


def test_invalid_confidence_is_rejected():
    incident_id = new_incident()
    bad = diagnosis("low")
    bad["confidence"] = 1.5
    response = client.post(f"/incidents/{incident_id}/diagnosis", json=bad)
    assert response.status_code == 422


def test_audit_records_the_diagnosis():
    incident_id = new_incident()
    client.post(f"/incidents/{incident_id}/diagnosis", json=diagnosis("low"))
    entries = client.get(f"/incidents/{incident_id}/audit").json()
    assert len(entries) == 1
    assert entries[0]["action"] == "diagnosis_added"
