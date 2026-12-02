
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from contracts.enums import RecoveryAction
from recovery.api_client import RecoveryAPIClient, RecoveryAPIError
from recovery.coordinator import coordinate_recovery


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
            operation=lambda key: "provisioning completed",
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
            operation=lambda key: "operation completed",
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

        def operation(key):
            calls.append(key)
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


def test_generated_idempotency_key_is_passed_to_operation():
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

        received_keys = []

        def operation(key):
            received_keys.append(key)
            return "provisioning completed"

        result = coordinate_recovery(
            api,
            "INC-0001",
            operation,
            action_type=RecoveryAction.RETRY,
            automatic=True,
            verify=lambda value: value == "provisioning completed",
        )

        assert received_keys == ["ORD-1025-retry-1"]
        assert result["action"]["idempotency_key"] == "ORD-1025-retry-1"


@pytest.mark.parametrize(
    ("status_code", "error_code"),
    [
        (403, "auto_recovery_not_allowed"),
        (422, "idempotency_key_required"),
    ],
)
def test_coordinator_propagates_backend_recovery_errors(
    status_code,
    error_code,
):
    class FakeAPI:
        def get_incident(self, incident_id):
            return {
                "incident_id": incident_id,
                "order_id": "ORD-1025",
            }

        def get_recovery_attempts(self, incident_id):
            return []

        def record_recovery(self, incident_id, payload):
            raise RecoveryAPIError(
                status_code=status_code,
                code=error_code,
                message="Backend rejected recovery",
            )

    with pytest.raises(RecoveryAPIError) as error:
        coordinate_recovery(
            FakeAPI(),
            "INC-0001",
            operation=lambda key: "completed",
            action_type=RecoveryAction.RETRY,
            automatic=True,
            verify=lambda result: True,
        )

    assert error.value.status_code == status_code
    assert error.value.code == error_code


def test_internal_retries_reuse_same_idempotency_key():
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

        received_keys = []
        calls = 0

        def operation(key):
            nonlocal calls
            calls += 1
            received_keys.append(key)

            if calls < 3:
                raise TimeoutError("Temporary downstream timeout")

            return "provisioning completed"

        result = coordinate_recovery(
            api,
            "INC-0001",
            operation,
            action_type=RecoveryAction.RETRY,
            automatic=True,
            verify=lambda value: value == "provisioning completed",
        )

        assert calls == 3
        assert received_keys == [
            "ORD-1025-retry-1",
            "ORD-1025-retry-1",
            "ORD-1025-retry-1",
        ]
        assert result["action"]["idempotency_key"] == "ORD-1025-retry-1"
        assert result["action"]["verified"] is True
