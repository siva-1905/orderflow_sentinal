from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def make_incident(failure_type="gateway_timeout", service="provisioning", risk=None):
    client.post("/dev/seed")
    created = client.post(
        "/incidents",
        json={
            "order_id": "ORD-3001",
            "category": "api_error",
            "failure_type": failure_type,
            "failing_service": service,
            "evidence": ["test"],
        },
    )
    incident_id = created.json()["incident_id"]
    if risk:
        client.post(
            f"/incidents/{incident_id}/diagnosis",
            json={
                "root_cause": "test cause",
                "confidence": 0.9,
                "evidence": [],
                "risk_level": risk,
                "recommended_action": "test action",
            },
        )
    return incident_id


def body(**overrides):
    data = {"action_type": "retry", "attempt_number": 1, "automatic": True}
    data.update(overrides)
    return data


def check(incident_id, **overrides):
    return client.post(f"/incidents/{incident_id}/recovery/check", json=body(**overrides))


def record(incident_id, **overrides):
    payload = body(result="failed", verified=False, **overrides)
    return client.post(f"/incidents/{incident_id}/recovery", json=payload)


def test_check_allows_and_writes_nothing():
    incident_id = make_incident(risk="low")
    audit_before = len(client.get(f"/incidents/{incident_id}/audit").json())
    response = check(incident_id)
    assert response.status_code == 200
    assert response.json()["allowed"] is True
    assert response.json()["next_attempt_number"] == 1
    assert client.get(f"/incidents/{incident_id}/recovery").json() == []
    assert client.get(f"/incidents/{incident_id}").json()["status"] == "diagnosed"
    assert len(client.get(f"/incidents/{incident_id}/audit").json()) == audit_before


def test_uncertain_payment_automatic_is_refused_before_anything_runs():
    incident_id = make_incident("payment_uncertain", "payment", risk="low")
    early = check(incident_id, automatic=True)
    assert early.status_code == 409  # it waits for a person first
    assert early.json()["code"] == "recovery_not_allowed"
    client.post(
        f"/incidents/{incident_id}/approval",
        json={"decision": "approve", "operator": "tester"},
    )
    response = check(incident_id, automatic=True)
    assert response.status_code == 403
    assert response.json()["code"] == "auto_recovery_not_allowed"
    assert client.get(f"/incidents/{incident_id}/recovery").json() == []


def test_uncertain_payment_manual_retry_needs_a_key():
    incident_id = make_incident("payment_uncertain", "payment", risk="low")
    client.post(
        f"/incidents/{incident_id}/approval",
        json={"decision": "approve", "operator": "tester"},
    )
    response = check(incident_id, automatic=False)
    assert response.status_code == 422
    assert response.json()["code"] == "idempotency_key_required"
    ok = check(incident_id, automatic=False, idempotency_key="pay-ORD-3001-1")
    assert ok.status_code == 200


def test_existing_key_says_do_not_run_again():
    incident_id = make_incident(risk="low")
    assert record(incident_id, idempotency_key="k-1").status_code == 200
    response = check(incident_id, idempotency_key="k-1")
    assert response.status_code == 200
    assert response.json()["allowed"] is False
    assert response.json()["duplicate"] is True


def test_out_of_sequence_attempt_is_refused():
    incident_id = make_incident(risk="low")
    response = check(incident_id, attempt_number=2)
    assert response.status_code == 409
    assert response.json()["code"] == "attempt_out_of_sequence"


def test_incident_not_diagnosed_is_refused():
    incident_id = make_incident(risk=None)
    response = check(incident_id)
    assert response.status_code == 409
    assert response.json()["code"] == "recovery_not_allowed"


def test_unknown_incident_is_404():
    client.post("/dev/seed")
    assert check("INC-9999").status_code == 404


def test_check_and_record_always_agree():
    scenarios = [
        ("gateway_timeout", "provisioning", "low", {}),
        ("gateway_timeout", "provisioning", "medium", {}),
        ("payment_uncertain", "payment", "low", {}),
        ("payment_uncertain", "payment", "low", {"automatic": False}),
        ("gateway_timeout", "provisioning", "low", {"attempt_number": 2}),
        ("gateway_timeout", "provisioning", None, {}),
    ]
    for failure_type, service, risk, overrides in scenarios:
        incident_id = make_incident(failure_type, service, risk)
        checked = check(incident_id, **overrides)
        recorded = record(incident_id, **overrides)
        assert checked.status_code == recorded.status_code, (failure_type, risk, overrides)
        assert checked.json().get("code") == recorded.json().get("code")