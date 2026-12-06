from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def make_incident(failure_type="gateway_timeout", service="provisioning") -> str:
    client.post("/dev/seed")
    response = client.post(
        "/incidents",
        json={
            "order_id": "ORD-3001",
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


def post_recovery(incident_id, number, result="failed", verified=False,
                  automatic=True, key=None, action="retry"):
    body = {
        "action_type": action,
        "attempt_number": number,
        "automatic": automatic,
        "result": result,
        "verified": verified,
    }
    if key:
        body["idempotency_key"] = key
    return client.post(f"/incidents/{incident_id}/recovery", json=body)


def decide(incident_id, decision):
    return client.post(
        f"/incidents/{incident_id}/approval",
        json={"decision": decision, "operator": "tester"},
    )


def test_verified_success_resolves_incident():
    incident_id = make_incident()
    diagnose(incident_id, "low")
    response = post_recovery(incident_id, 1, result="success", verified=True)
    body = response.json()
    assert response.status_code == 200
    assert body["duplicate"] is False
    assert body["incident"]["status"] == "resolved"
    audit_entries = client.get(f"/incidents/{incident_id}/audit").json()
    assert any(entry["action"] == "recovery_recorded" for entry in audit_entries)


def test_unverified_success_does_not_resolve():
    incident_id = make_incident()
    diagnose(incident_id, "low")
    body = post_recovery(incident_id, 1, result="success", verified=False).json()
    assert body["incident"]["status"] == "recovering"


def test_medium_risk_can_be_recovered_automatically():
    incident_id = make_incident()
    diagnose(incident_id, "medium")
    allowed = post_recovery(incident_id, 1, automatic=True)
    assert allowed.status_code == 200


def test_high_risk_after_human_approval_is_not_automatic():
    incident_id = make_incident()
    diagnose(incident_id, "high")
    assert decide(incident_id, "approve").json()["status"] == "recovering"
    refused = post_recovery(incident_id, 1, automatic=True)
    assert refused.status_code == 403
    assert refused.json()["code"] == "auto_recovery_not_allowed"
    allowed = post_recovery(incident_id, 1, automatic=False)
    assert allowed.status_code == 200


def test_uncertain_payment_is_never_retried_automatically():
    incident_id = make_incident(failure_type="payment_uncertain", service="payment")
    diagnose(incident_id, "low")  # no verified human fix yet, so it waits for a person
    early = post_recovery(incident_id, 1)
    assert early.status_code == 409
    assert early.json()["code"] == "recovery_not_allowed"
    client.post(
        f"/incidents/{incident_id}/approval",
        json={"decision": "approve", "operator": "tester"},
    )
    response = post_recovery(incident_id, 1)
    assert response.status_code == 403
    assert response.json()["code"] == "auto_recovery_not_allowed"


def test_third_failed_retry_escalates():
    incident_id = make_incident()
    diagnose(incident_id, "low")
    first = post_recovery(incident_id, 1).json()
    second = post_recovery(incident_id, 2).json()
    third = post_recovery(incident_id, 3).json()
    assert first["incident"]["status"] == "recovering"
    assert second["incident"]["status"] == "recovering"
    assert third["incident"]["status"] == "escalated"


def test_out_of_sequence_attempt_is_rejected():
    incident_id = make_incident()
    diagnose(incident_id, "low")
    response = post_recovery(incident_id, 2)
    assert response.status_code == 409
    assert response.json()["code"] == "attempt_out_of_sequence"


def test_same_idempotency_key_creates_one_action():
    incident_id = make_incident()
    diagnose(incident_id, "low")
    first = post_recovery(incident_id, 1, key="ret-ORD-3001-001")
    second = post_recovery(incident_id, 1, key="ret-ORD-3001-001")
    assert first.json()["duplicate"] is False
    assert second.json()["duplicate"] is True
    actions = client.get(f"/incidents/{incident_id}/recovery").json()
    assert len(actions) == 1


def test_approval_moves_to_recovering():
    incident_id = make_incident()
    diagnose(incident_id, "high")
    assert decide(incident_id, "approve").json()["status"] == "recovering"


def test_rejection_escalates():
    incident_id = make_incident()
    diagnose(incident_id, "high")
    assert decide(incident_id, "reject").json()["status"] == "escalated"


def test_approval_requires_pending_state():
    incident_id = make_incident()
    response = decide(incident_id, "approve")
    assert response.status_code == 409
    assert response.json()["code"] == "approval_not_pending"


def test_no_recovery_on_escalated_incident():
    incident_id = make_incident()
    diagnose(incident_id, "high")
    response = post_recovery(incident_id, 1)
    assert response.status_code == 409
    assert response.json()["code"] == "recovery_not_allowed"


def test_manual_retry_of_uncertain_payment_requires_idempotency_key():
    incident_id = make_incident(failure_type="payment_uncertain", service="payment")
    diagnose(incident_id, "medium")
    decide(incident_id, "approve")
    refused = post_recovery(incident_id, 1, automatic=False)
    assert refused.status_code == 422
    assert refused.json()["code"] == "idempotency_key_required"
    allowed = post_recovery(incident_id, 1, automatic=False, key="pay-ORD-3001-001")
    assert allowed.status_code == 200
