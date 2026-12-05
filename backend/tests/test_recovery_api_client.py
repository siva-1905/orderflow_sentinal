
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from recovery.api_client import RecoveryAPIClient, RecoveryAPIError


@pytest.fixture
def api():
    with TestClient(app) as http_client:
        yield RecoveryAPIClient(http_client)


def test_list_diagnosed_incidents(api):
    api.client.post("/dev/seed")

    incidents = api.list_diagnosed_incidents()

    assert isinstance(incidents, list)


def test_get_unknown_incident_returns_backend_error(api):
    with pytest.raises(RecoveryAPIError) as error:
        api.get_incident("INC-9999")

    assert error.value.status_code == 404
    assert error.value.code == "incident_not_found"


def test_get_recovery_attempts(api):
    api.client.post("/dev/seed")

    attempts = api.get_recovery_attempts("INC-0001")

    assert isinstance(attempts, list)


def test_get_resolution_calls_correct_endpoint(api, monkeypatch):
    captured = {}

    def mock_request(method, path, **kwargs):
        captured["method"] = method
        captured["path"] = path
        captured["kwargs"] = kwargs
        return None

    monkeypatch.setattr(api, "_request", mock_request)

    result = api.get_resolution("INC-0001")

    assert result is None
    assert captured["method"] == "GET"
    assert captured["path"] == "/incidents/INC-0001/resolution"
    assert captured["kwargs"] == {}


def test_get_resolution_returns_saved_human_fix(api, monkeypatch):
    expected = {
        "action_type": "retry",
        "notes": "Human fixed the previous failure",
    }

    def mock_request(method, path, **kwargs):
        return expected

    monkeypatch.setattr(api, "_request", mock_request)

    result = api.get_resolution("INC-0001")

    assert result == expected
    assert result["action_type"] == "retry"


def test_record_recovery_and_read_attempt(api):
    api.client.post("/dev/seed")

    diagnosis = api.client.post(
        "/incidents/INC-0001/diagnosis",
        json={
            "root_cause": "Temporary provisioning timeout",
            "confidence": 0.9,
            "evidence": [],
            "risk_level": "low",
            "recommended_action": "retry",
        },
    )
    assert diagnosis.status_code == 200

    payload = {
        "action_type": "retry",
        "attempt_number": 1,
        "automatic": True,
        "result": "success",
        "verified": True,
        "notes": "Test recovery",
    }

    recorded = api.record_recovery("INC-0001", payload)

    assert recorded["duplicate"] is False
    assert recorded["incident"]["status"] == "resolved"

    attempts = api.get_recovery_attempts("INC-0001")

    assert len(attempts) == 1
    assert attempts[0]["attempt_number"] == 1


def test_verify_recovery_calls_correct_endpoint(api, monkeypatch):
    captured = {}

    def mock_request(method, path, **kwargs):
        captured["method"] = method
        captured["path"] = path
        captured["kwargs"] = kwargs
        return {"verified": True, "incident": {"status": "resolved"}}

    monkeypatch.setattr(api, "_request", mock_request)

    result = api.verify_recovery("INC-0001", 1)

    assert result["verified"] is True
    assert captured["method"] == "POST"
    assert captured["path"] == "/incidents/INC-0001/recovery/1/verify"
    assert captured["kwargs"] == {}


def test_verify_recovery_rejects_invalid_attempt_number(api):
    with pytest.raises(ValueError):
        api.verify_recovery("INC-0001", 0)


def test_verify_recovery_preserves_backend_404_error(api, monkeypatch):
    def mock_request(method, path, **kwargs):
        raise RecoveryAPIError(
            status_code=404,
            code="recovery_attempt_not_found",
            message="Recovery attempt not found",
        )

    monkeypatch.setattr(api, "_request", mock_request)

    with pytest.raises(RecoveryAPIError) as error:
        api.verify_recovery("INC-0001", 1)

    assert error.value.status_code == 404
    assert error.value.code == "recovery_attempt_not_found"


def test_verify_recovery_preserves_backend_409_error(api, monkeypatch):
    def mock_request(method, path, **kwargs):
        raise RecoveryAPIError(
            status_code=409,
            code="recovery_not_allowed",
            message="Recovery attempt cannot be verified",
        )

    monkeypatch.setattr(api, "_request", mock_request)

    with pytest.raises(RecoveryAPIError) as error:
        api.verify_recovery("INC-0001", 1)

    assert error.value.status_code == 409
    assert error.value.code == "recovery_not_allowed"


def test_check_recovery_allows_valid_attempt(api):
    api.client.post("/dev/seed")

    diagnosis = api.client.post(
        "/incidents/INC-0001/diagnosis",
        json={
            "root_cause": "Temporary provisioning timeout",
            "confidence": 0.9,
            "evidence": [],
            "risk_level": "low",
            "recommended_action": "retry",
        },
    )
    assert diagnosis.status_code == 200

    payload = {
        "action_type": "retry",
        "attempt_number": 1,
        "automatic": True,
        "idempotency_key": "ORD-1025-retry-1",
    }

    result = api.check_recovery("INC-0001", payload)

    assert result["allowed"] is True
    assert result["duplicate"] is False
    assert result["next_attempt_number"] == 1

    # Pre-flight must not record an attempt.
    assert api.get_recovery_attempts("INC-0001") == []
