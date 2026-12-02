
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
