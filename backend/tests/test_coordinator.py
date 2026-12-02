
from fastapi.testclient import TestClient

from backend.app.main import app
from contracts.enums import RecoveryAction
from recovery.api_client import RecoveryAPIClient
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