
"""Tests for the OrderFlow Sentinel root-cause analysis engine."""

from datetime import datetime, timezone

import pytest

from contracts.enums import (
    FailureCategory,
    FailureType,
    IncidentStatus,
    RiskLevel,
    Service,
)
from contracts.models import Incident, OrderEvent
from rca.engine import diagnose
from rca.rules import (
    DIAGNOSIS_RULES,
    get_diagnosis_rule,
    get_supported_failure_types,
)


def create_incident(
    failure_type: FailureType,
    service: Service,
    category: FailureCategory = FailureCategory.API_ERROR,
    order_id: str = "ORD-1025",
) -> Incident:
    """Create an incident for testing."""
    now = datetime.now(timezone.utc)

    return Incident(
        incident_id="INC-0001",
        order_id=order_id,
        category=category,
        failure_type=failure_type,
        failing_service=service,
        evidence=[],
        status=IncidentStatus.DETECTED,
        root_cause=None,
        confidence=None,
        risk_level=None,
        recommended_action=None,
        version=1,
        created_at=now,
        updated_at=now,
    )


def create_event(
    event_id: str,
    service: Service,
    status_code: int | None,
    latency_ms: int,
    order_id: str = "ORD-1025",
    retry_count: int = 0,
    idempotency_key: str | None = None,
    error_message: str | None = None,
) -> OrderEvent:
    """Create an order event for testing."""
    return OrderEvent(
        event_id=event_id,
        order_id=order_id,
        service=service,
        status_code=status_code,
        latency_ms=latency_ms,
        retry_count=retry_count,
        idempotency_key=idempotency_key,
        error_message=error_message,
        timestamp=datetime.now(timezone.utc),
    )


class TestDiagnosisRules:
    """Tests for failure-specific diagnosis rules."""

    def test_all_failure_types_have_rules(self):
        """Every FailureType enum must have a diagnosis rule."""
        assert set(get_supported_failure_types()) == set(FailureType)
        assert set(DIAGNOSIS_RULES) == set(FailureType)

    def test_rule_contains_required_information(self):
        """Every rule must contain diagnosis and safety information."""
        for rule in DIAGNOSIS_RULES.values():
            assert rule.root_cause
            assert rule.recommended_action
            assert rule.reasoning
            assert rule.retry_condition
            assert isinstance(rule.risk_level, RiskLevel)

    def test_payment_uncertain_is_high_risk(self):
        """Payment uncertainty must always have a high-risk rule."""
        rule = get_diagnosis_rule(FailureType.PAYMENT_UNCERTAIN)

        assert rule.risk_level == RiskLevel.HIGH
        assert "reconciliation" in rule.recommended_action.lower()

    def test_business_rejection_does_not_recommend_retry(self):
        """Business rejection must recommend escalation."""
        rule = get_diagnosis_rule(FailureType.BUSINESS_REJECT)

        assert rule.risk_level == RiskLevel.HIGH
        assert "escalate" in rule.recommended_action.lower()


class TestRcaEngine:
    """Tests for the complete RCA diagnosis pipeline."""

    def test_gateway_timeout_with_idempotency_evidence(self):
        """A provisioning timeout with retry-safety evidence is low risk."""
        incident = create_incident(
            FailureType.GATEWAY_TIMEOUT,
            Service.PROVISIONING,
        )

        events = [
            create_event(
                "EVT-001",
                Service.CRM,
                200,
                500,
            ),
            create_event(
                "EVT-002",
                Service.OMS,
                200,
                700,
            ),
            create_event(
                "EVT-003",
                Service.INVENTORY,
                200,
                800,
            ),
            create_event(
                "EVT-004",
                Service.PAYMENT,
                200,
                600,
            ),
            create_event(
                "EVT-005",
                Service.PROVISIONING,
                504,
                30000,
                idempotency_key="IDEMP-1025",
                error_message="Provisioning gateway timeout",
            ),
        ]

        result = diagnose(incident, events)

        assert result.root_cause
        assert 0.0 <= result.confidence <= 1.0
        assert result.risk_level == RiskLevel.LOW
        assert "retry" in result.recommended_action.lower()
        assert result.evidence

    def test_gateway_timeout_without_idempotency_evidence(self):
        """A timeout without retry-safety evidence must not be low risk."""
        incident = create_incident(
            FailureType.GATEWAY_TIMEOUT,
            Service.PROVISIONING,
        )

        events = [
            create_event(
                "EVT-006",
                Service.PROVISIONING,
                504,
                30000,
                error_message="Gateway timeout",
            )
        ]

        result = diagnose(incident, events)

        assert result.risk_level == RiskLevel.MEDIUM

    def test_payment_uncertain_requires_escalation(self):
        """Payment uncertainty must never be automatically retried."""
        incident = create_incident(
            FailureType.PAYMENT_UNCERTAIN,
            Service.PAYMENT,
        )

        events = [
            create_event(
                "EVT-007",
                Service.PAYMENT,
                504,
                30000,
                idempotency_key="IDEMP-PAY-1026",
                error_message="Payment gateway timeout",
            )
        ]

        result = diagnose(incident, events)

        assert result.risk_level == RiskLevel.HIGH
        assert "reconciliation" in result.recommended_action.lower()
        assert any(
            "Automatic recovery permitted by RCA risk policy: False"
            in item
            for item in result.evidence
        )

    def test_validation_rejection_requires_correction(self):
        """Validation failures must recommend correcting the input."""
        incident = create_incident(
            FailureType.VALIDATION_REJECT,
            Service.OMS,
            FailureCategory.ORDER_REJECTION,
            "ORD-1027",
        )

        events = [
            create_event(
                "EVT-008",
                Service.OMS,
                422,
                400,
                order_id="ORD-1027",
                error_message="Address format is invalid",
            )
        ]

        result = diagnose(incident, events)

        assert result.risk_level == RiskLevel.MEDIUM
        assert "correct" in result.recommended_action.lower()
        assert result.confidence > 0

    def test_business_rejection_requires_escalation(self):
        """Business-rule rejections must remain high risk."""
        incident = create_incident(
            FailureType.BUSINESS_REJECT,
            Service.INVENTORY,
            FailureCategory.ORDER_REJECTION,
        )

        events = [
            create_event(
                "EVT-009",
                Service.INVENTORY,
                422,
                500,
                error_message="Inventory eligibility condition failed",
            )
        ]

        result = diagnose(incident, events)

        assert result.risk_level == RiskLevel.HIGH
        assert "escalate" in result.recommended_action.lower()

    def test_slow_successful_response_is_not_described_as_http_error(self):
        """A slow HTTP 200 response must remain a successful response."""
        incident = create_incident(
            FailureType.REQUEST_TIMEOUT,
            Service.INVENTORY,
        )

        events = [
            create_event(
                "EVT-010",
                Service.INVENTORY,
                200,
                7200,
            )
        ]

        result = diagnose(incident, events)

        assert any(
            "successful HTTP response" in item
            and "elevated latency" in item
            for item in result.evidence
        )

        assert not any(
            "returned HTTP 504" in item
            for item in result.evidence
        )

    def test_empty_events_return_insufficient_confidence(self):
        """An incident without related events should have low confidence."""
        incident = create_incident(
            FailureType.GATEWAY_TIMEOUT,
            Service.PROVISIONING,
        )

        result = diagnose(incident, [])

        assert result.confidence < 0.50
        assert result.evidence

    def test_mismatched_order_events_are_rejected(self):
        """Events from another order must not be included in diagnosis."""
        incident = create_incident(
            FailureType.GATEWAY_TIMEOUT,
            Service.PROVISIONING,
        )

        events = [
            create_event(
                "EVT-011",
                Service.PROVISIONING,
                504,
                30000,
                order_id="ORD-9999",
            )
        ]

        with pytest.raises(ValueError):
            diagnose(incident, events)

    def test_result_matches_shared_diagnosis_contract(self):
        """The engine must return the existing DiagnosisIn model."""
        from contracts.models import DiagnosisIn

        incident = create_incident(
            FailureType.SERVER_ERROR,
            Service.OMS,
        )

        events = [
            create_event(
                "EVT-012",
                Service.OMS,
                503,
                1000,
                error_message="Internal server error",
            )
        ]

        result = diagnose(incident, events)

        assert isinstance(result, DiagnosisIn)
        assert 0.0 <= result.confidence <= 1.0
        assert isinstance(result.evidence, list)
        assert isinstance(result.risk_level, RiskLevel)
