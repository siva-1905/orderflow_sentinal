
import pytest
from unittest.mock import Mock

from fastapi.testclient import TestClient

from backend.app.main import app
from contracts.enums import RecoveryAction
from recovery.api_client import RecoveryAPIClient, RecoveryAPIError
from recovery.coordinator import (
    coordinate_recovery,
    verify_recovery_attempt,
)


def test_coordinator_records_successful_recovery():
    with TestClient(app) as client:
        api = RecoveryAPIClient(client)

        # Load sample incidents.
        client.post("/dev/seed")

        # Diagnose the first incident so recovery is allowed.
        diagnosis = client.post(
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

        # Execute and record recovery.
        result = coordinate_recovery(
            api,
            "INC-0001",
            operation=lambda: "provisioning completed",
            action_type=RecoveryAction.RETRY,
            automatic=True,
            verify=lambda result: result == "provisioning completed",
        )

        assert result["duplicate"] is False
        assert result["action"]["attempt_number"] == 1
        assert result["action"]["result"] == "success"
        assert result["action"]["verified"] is True
        assert result["incident"]["status"] == "resolved"

        # Confirm the backend stored the recovery attempt.
        attempts = api.get_recovery_attempts("INC-0001")
        assert len(attempts) == 1


def test_unverified_success_does_not_resolve_incident():
    with TestClient(app) as client:
        api = RecoveryAPIClient(client)

        client.post("/dev/seed")

        diagnosis = client.post(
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

        result = coordinate_recovery(
            api,
            "INC-0001",
            operation=lambda: "operation completed",
            action_type=RecoveryAction.RETRY,
            automatic=True,
            verify=lambda result: result == "some other value",
        )

        assert result["action"]["result"] == "success"
        assert result["action"]["verified"] is False
        assert result["incident"]["status"] == "recovering"


def test_duplicate_idempotency_key_does_not_repeat_operation():
    with TestClient(app) as client:
        api = RecoveryAPIClient(client)
        client.post("/dev/seed")

        diagnosis = client.post(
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

        calls = []

        def operation():
            calls.append("called")
            return "provisioning completed"

        first = coordinate_recovery(
            api,
            "INC-0001",
            operation,
            action_type=RecoveryAction.RETRY,
            automatic=True,
            verify=lambda result: result == "provisioning completed",
            idempotency_key="test-key-001",
        )

        second = coordinate_recovery(
            api,
            "INC-0001",
            operation,
            action_type=RecoveryAction.RETRY,
            automatic=True,
            verify=lambda result: result == "provisioning completed",
            idempotency_key="test-key-001",
        )

        assert first["duplicate"] is False
        assert second["duplicate"] is True
        assert len(calls) == 1


# New tests for the separate verification endpoint.


def test_verify_recovery_attempt_success():
    api = Mock(spec=RecoveryAPIClient)

    expected = {
        "action": {"attempt_number": 1, "verified": True},
        "incident": {"status": "resolved"},
    }

    api.verify_recovery.return_value = expected

    result = verify_recovery_attempt(api, "INC-0001", 1)

    assert result == expected
    api.verify_recovery.assert_called_once_with("INC-0001", 1)


def test_verify_recovery_attempt_not_found():
    api = Mock(spec=RecoveryAPIClient)

    api.verify_recovery.side_effect = RecoveryAPIError(
        404,
        "recovery_attempt_not_found",
        "Attempt not found",
    )

    with pytest.raises(RecoveryAPIError) as error:
        verify_recovery_attempt(api, "INC-0001", 1)

    assert error.value.status_code == 404
    api.verify_recovery.assert_called_once_with("INC-0001", 1)


def test_verify_recovery_attempt_already_verified():
    api = Mock(spec=RecoveryAPIClient)

    api.verify_recovery.side_effect = RecoveryAPIError(
        409,
        "already_verified",
        "Attempt already verified",
    )

    result = verify_recovery_attempt(api, "INC-0001", 1)

    assert result["already_verified"] is True
    api.verify_recovery.assert_called_once_with("INC-0001", 1)


@pytest.mark.parametrize(
    "error_code",
    [
        "attempt_not_successful",
        "incident_not_recovering",
    ],
)
def test_verify_recovery_attempt_other_conflicts(error_code):
    api = Mock(spec=RecoveryAPIClient)

    api.verify_recovery.side_effect = RecoveryAPIError(
        409,
        error_code,
        "Verification not allowed",
    )

    with pytest.raises(RecoveryAPIError) as error:
        verify_recovery_attempt(api, "INC-0001", 1)

    assert error.value.status_code == 409
    assert error.value.code == error_code
    api.verify_recovery.assert_called_once_with("INC-0001", 1)


def test_verify_recovery_attempt_does_not_retry_4xx():
    api = Mock(spec=RecoveryAPIClient)

    api.verify_recovery.side_effect = RecoveryAPIError(
        404,
        "incident_not_found",
        "Incident not found",
    )

    with pytest.raises(RecoveryAPIError):
        verify_recovery_attempt(api, "INC-0001", 1)

    assert api.verify_recovery.call_count == 1


def test_verify_recovery_attempt_rejects_invalid_attempt_number():
    api = Mock(spec=RecoveryAPIClient)

    with pytest.raises(ValueError):
        verify_recovery_attempt(api, "INC-0001", 0)

    api.verify_recovery.assert_not_called()
