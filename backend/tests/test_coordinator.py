
import httpx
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
from recovery.idempotency import (
    build_idempotency_key,
    build_payment_idempotency_key,
)


def test_coordinator_records_successful_recovery():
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
        assert result["needs_attention"] is True


def test_previous_unverified_success_is_not_run_again():
    class FakeAPI:
        def __init__(self):
            self.preflight_called = False

        def get_incident(self, incident_id):
            return {
                "incident_id": incident_id,
                "order_id": "ORD-1025",
                "failure_type": "gateway_timeout",
                "risk_level": "low",
            }

        def get_recovery_attempts(self, incident_id):
            return [
                {
                    "attempt_number": 1,
                    "result": "success",
                    "verified": False,
                }
            ]

        def check_recovery(self, incident_id, payload):
            self.preflight_called = True
            raise AssertionError(
                "Pre-flight must not run for an unverified success"
            )

    api = FakeAPI()
    calls = []

    result = coordinate_recovery(
        api,
        "INC-0001",
        operation=lambda key: calls.append(key),
        action_type=RecoveryAction.RETRY,
        automatic=False,
        verify=lambda value: True,
    )

    assert result["needs_attention"] is True
    assert result["action"]["verified"] is False
    assert calls == []
    assert api.preflight_called is False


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


# Tests for the separate verification endpoint.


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
def test_coordinator_propagates_backend_preflight_errors(
    status_code,
    error_code,
):
    class FakeAPI:
        def get_incident(self, incident_id):
            return {
                "incident_id": incident_id,
                "order_id": "ORD-1025",
                "failure_type": "gateway_timeout",
                "risk_level": "low",
            }

        def get_recovery_attempts(self, incident_id):
            return []

        def check_recovery(self, incident_id, payload):
            raise RecoveryAPIError(
                status_code=status_code,
                code=error_code,
                message="Backend rejected recovery",
            )

    calls = []

    with pytest.raises(RecoveryAPIError) as error:
        coordinate_recovery(
            FakeAPI(),
            "INC-0001",
            operation=lambda key: calls.append(key),
            action_type=RecoveryAction.RETRY,
            automatic=True,
            verify=lambda result: True,
        )

    assert error.value.status_code == status_code
    assert error.value.code == error_code
    assert calls == []


def test_recording_error_after_execution_returns_needs_attention():
    class FakeAPI:
        def get_incident(self, incident_id):
            return {
                "incident_id": incident_id,
                "order_id": "ORD-1025",
                "failure_type": "gateway_timeout",
                "risk_level": "low",
            }

        def get_recovery_attempts(self, incident_id):
            return []

        def check_recovery(self, incident_id, payload):
            return {
                "allowed": True,
                "duplicate": False,
                "next_attempt_number": 1,
            }

        def record_recovery(self, incident_id, payload):
            raise RecoveryAPIError(
                status_code=409,
                code="recovery_not_allowed",
                message="Backend rejected recovery record",
            )

    calls = []

    result = coordinate_recovery(
        FakeAPI(),
        "INC-0001",
        operation=lambda key: calls.append(key) or "completed",
        action_type=RecoveryAction.RETRY,
        automatic=True,
        verify=lambda value: True,
    )

    assert calls == ["ORD-1025-retry-1"]
    assert result["needs_attention"] is True
    assert result["operation_executed"] is True
    assert result["error_code"] == "recovery_not_allowed"


def test_recording_network_error_returns_needs_attention():
    class FakeAPI:
        def get_incident(self, incident_id):
            return {
                "incident_id": incident_id,
                "order_id": "ORD-1025",
                "failure_type": "gateway_timeout",
                "risk_level": "low",
            }

        def get_recovery_attempts(self, incident_id):
            return []

        def check_recovery(self, incident_id, payload):
            return {
                "allowed": True,
                "duplicate": False,
                "next_attempt_number": 1,
            }

        def record_recovery(self, incident_id, payload):
            raise httpx.ConnectError("Backend connection was lost")

    calls = []

    result = coordinate_recovery(
        FakeAPI(),
        "INC-0001",
        operation=lambda key: calls.append(key) or "completed",
        action_type=RecoveryAction.RETRY,
        automatic=True,
        verify=lambda value: True,
    )

    assert calls == ["ORD-1025-retry-1"]
    assert result["needs_attention"] is True
    assert result["operation_executed"] is True
    assert result["error_code"] == "backend_connection_error"
    assert "Backend connection was lost" in result["error_message"]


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


# Automatic recovery risk rules:
# - LOW: allowed, except uncertain payments.
# - MEDIUM: allowed.
# - HIGH: allowed only with a saved human resolution.


@pytest.mark.parametrize(
    ("failure_type", "risk_level"),
    [
        ("payment_uncertain", "low"),
        ("gateway_timeout", "high"),
    ],
)
def test_automatic_recovery_is_blocked_before_operation(
    failure_type,
    risk_level,
):
    class FakeAPI:
        def get_incident(self, incident_id):
            return {
                "incident_id": incident_id,
                "order_id": "ORD-1025",
                "failure_type": failure_type,
                "risk_level": risk_level,
            }

        def get_recovery_attempts(self, incident_id):
            return []

    calls = []

    def operation(key):
        calls.append(key)
        return "completed"

    with pytest.raises(ValueError):
        coordinate_recovery(
            FakeAPI(),
            "INC-0001",
            operation,
            action_type=RecoveryAction.RETRY,
            automatic=True,
            verify=lambda result: True,
        )

    assert calls == []


@pytest.mark.parametrize(
    ("risk_level", "has_resolution"),
    [
        ("medium", False),
        ("high", True),
    ],
)
def test_automatic_recovery_allows_medium_and_resolved_high_risk(
    risk_level,
    has_resolution,
):
    class FakeAPI:
        def get_incident(self, incident_id):
            return {
                "incident_id": incident_id,
                "order_id": "ORD-1025",
                "failure_type": "gateway_timeout",
                "risk_level": risk_level,
            }

        def get_recovery_attempts(self, incident_id):
            return []

        def check_recovery(self, incident_id, payload):
            return {
                "allowed": True,
                "duplicate": False,
                "next_attempt_number": 1,
            }

        def record_recovery(self, incident_id, payload):
            return {
                "action": payload,
                "incident": {
                    "incident_id": incident_id,
                    "status": "resolved",
                },
            }

    api = FakeAPI()
    calls = []

    def operation(key):
        calls.append(key)
        return "completed"

    result = coordinate_recovery(
        api,
        "INC-0001",
        operation,
        action_type=RecoveryAction.RETRY,
        automatic=True,
        verify=lambda value: value == "completed",
        has_resolution=has_resolution,
    )

    assert len(calls) == 1
    assert result["action"]["result"] == "success"
    assert result["action"]["verified"] is True


def test_payment_recovery_uses_stable_payment_key_and_attempt_key_for_backend():
    class FakeAPI:
        def __init__(self):
            self.preflight_payload = None
            self.record_payload = None

        def get_incident(self, incident_id):
            return {
                "incident_id": incident_id,
                "order_id": "ORD-1025",
                "failure_type": "payment_uncertain",
                "risk_level": "low",
            }

        def get_recovery_attempts(self, incident_id):
            return []

        def check_recovery(self, incident_id, payload):
            self.preflight_payload = payload
            return {
                "allowed": True,
                "duplicate": False,
                "next_attempt_number": 1,
            }

        def record_recovery(self, incident_id, payload):
            self.record_payload = payload
            return {
                "duplicate": False,
                "action": {
                    "result": payload["result"],
                    "verified": payload["verified"],
                    "idempotency_key": payload["idempotency_key"],
                },
            }

    api = FakeAPI()
    received_payment_keys = []

    result = coordinate_recovery(
        api,
        "INC-0001",
        operation=lambda key: received_payment_keys.append(key) or "payment checked",
        action_type=RecoveryAction.RETRY,
        automatic=False,
        verify=lambda value: value == "payment checked",
    )

    assert received_payment_keys == ["ORD-1025-payment"]
    assert api.preflight_payload["idempotency_key"] == "ORD-1025-retry-1"
    assert api.record_payload["idempotency_key"] == "ORD-1025-retry-1"
    assert result["action"]["idempotency_key"] == "ORD-1025-retry-1"


def test_recovery_attempt_keys_are_different_for_each_attempt():
    first_key = build_idempotency_key(
        "ORD-1025",
        RecoveryAction.RETRY,
        1,
    )
    second_key = build_idempotency_key(
        "ORD-1025",
        RecoveryAction.RETRY,
        2,
    )

    assert first_key == "ORD-1025-retry-1"
    assert second_key == "ORD-1025-retry-2"
    assert first_key != second_key


def test_payment_idempotency_key_is_stable_for_order():
    first_key = build_payment_idempotency_key("ORD-1025")
    second_key = build_payment_idempotency_key("ORD-1025")

    assert first_key == "ORD-1025-payment"
    assert second_key == first_key


def test_payment_idempotency_key_requires_order_id():
    with pytest.raises(ValueError, match="order_id is required"):
        build_payment_idempotency_key("")
