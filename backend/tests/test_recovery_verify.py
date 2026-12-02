from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def make_incident() -> str:
    client.post("/dev/seed")
    response = client.post(
        "/incidents",
        json={
            "order_id": "ORD-3001",
            "category": "api_error",
            "failure_type": "gateway_timeout",
            "failing_service": "provisioning",
            "evidence": ["test"],
        },
    )
    return response.json()["incident_id"]


def diagnose(incident_id, risk="low"):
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


def post_recovery(incident_id, number, result="failed", verified=False):
    return client.post(
        f"/incidents/{incident_id}/recovery",
        json={
            "action_type": "retry",
            "attempt_number": number,
            "automatic": True,
            "result": result,
            "verified": verified,
        },
    )


def test_verify_resolves_incident_and_marks_attempt():
    incident_id = make_incident()
    diagnose(incident_id)
    posted = post_recovery(incident_id, 1, result="success", verified=False)
    assert posted.json()["incident"]["status"] == "recovering"

    response = client.post(f"/incidents/{incident_id}/recovery/1/verify")
    body = response.json()
    assert response.status_code == 200
    assert body["action"]["verified"] is True
    assert body["incident"]["status"] == "resolved"

    stored = client.get(f"/incidents/{incident_id}").json()
    assert stored["status"] == "resolved"
    audit_entries = client.get(f"/incidents/{incident_id}/audit").json()
    assert any(entry["action"] == "recovery_verified" for entry in audit_entries)

def test_verify_unknown_attempt_is_404():
    incident_id = make_incident()
    diagnose(incident_id)
    post_recovery(incident_id, 1, result="success", verified=False)

    response = client.post(f"/incidents/{incident_id}/recovery/7/verify")
    assert response.status_code == 404
    stored = client.get(f"/incidents/{incident_id}").json()
    assert stored["status"] == "recovering"


def test_verify_unknown_incident_is_404():
    make_incident()
    response = client.post("/incidents/INC-9999/recovery/1/verify")
    assert response.status_code == 404


def test_verify_failed_attempt_is_409_and_changes_nothing():
    incident_id = make_incident()
    diagnose(incident_id)
    post_recovery(incident_id, 1, result="failed")
    before = client.get(f"/incidents/{incident_id}").json()

    response = client.post(f"/incidents/{incident_id}/recovery/1/verify")
    after = client.get(f"/incidents/{incident_id}").json()
    assert response.status_code == 409
    assert after["status"] == before["status"]
    assert after["status"] != "resolved"


def test_verify_twice_is_409():
    incident_id = make_incident()
    diagnose(incident_id)
    post_recovery(incident_id, 1, result="success", verified=False)

    first = client.post(f"/incidents/{incident_id}/recovery/1/verify")
    second = client.post(f"/incidents/{incident_id}/recovery/1/verify")
    assert first.status_code == 200
    assert second.status_code == 409