
"""Risk assessment and recovery safety rules for OrderFlow Sentinel RCA.

This module evaluates the operational risk of an incident and determines
whether an automatic recovery action may be considered.

It does not execute recovery actions or approve operator requests.
"""

from dataclasses import dataclass
from typing import Sequence
from contracts.enums import Service
from contracts.enums import FailureType, RiskLevel
from contracts.models import Incident, OrderEvent
from rca.evidence import EvidenceSummary
from rca.rules import DiagnosisRule


@dataclass(frozen=True)
class RiskAssessment:
    """Represents the risk assessment of an incident.

    Attributes:
        risk_level: Final operational risk classification.
        automatic_recovery_allowed: Whether low-risk automatic recovery
            may be considered.
        recommended_action: Recommended next step after risk assessment.
        rationale: Explanation supporting the risk classification.
    """

    risk_level: RiskLevel
    automatic_recovery_allowed: bool
    recommended_action: str
    rationale: str


# Failure types that may qualify for low-risk automatic retry,
# provided safe-retry conditions are satisfied.
POTENTIALLY_RETRYABLE_FAILURES = {
    FailureType.GATEWAY_TIMEOUT,
    FailureType.SERVER_ERROR,
}


def _has_valid_retry_safety_evidence(
    incident: Incident,
    events: Sequence[OrderEvent],
    evidence_summary: EvidenceSummary,
) -> bool:
    """Check whether retrying the failed operation is reasonably safe."""

    if incident.failing_service == Service.PAYMENT:
        return False

    if not evidence_summary.has_idempotency_key:
        return False

    payment_events = [
        event for event in events
        if event.service == Service.PAYMENT
    ]

    for event in payment_events:
        if event.status_code is None or not 200 <= event.status_code < 300:
            return False

    return True


def assess_risk(
    incident: Incident,
    events: Sequence[OrderEvent],
    evidence_summary: EvidenceSummary,
    diagnosis_rule: DiagnosisRule,
) -> RiskAssessment:
    """Assess incident risk and determine automatic recovery eligibility.

    Risk is determined by failure type and operational safety conditions,
    not by the diagnosis confidence score.

    Args:
        incident: Incident being assessed.
        events: Related order events.
        evidence_summary: Evidence collected for the incident.
        diagnosis_rule: Baseline diagnosis rule for the failure type.

    Returns:
        A RiskAssessment containing the final risk level, recommended
        action, safety decision, and explanation.

    Raises:
        ValueError: If any supplied event belongs to another order.
    """
    if any(event.order_id != incident.order_id for event in events):
        raise ValueError(
            f"All events must belong to incident order {incident.order_id}."
        )

    failure_type = incident.failure_type

    # Payment outcome uncertainty is always high risk.
    if failure_type == FailureType.PAYMENT_UNCERTAIN:
        return RiskAssessment(
            risk_level=RiskLevel.HIGH,
            automatic_recovery_allowed=False,
            recommended_action=(
                "Escalate for payment reconciliation. Verify the "
                "transaction outcome before taking further action."
            ),
            rationale=(
                "The payment outcome is uncertain. Automatic retry could "
                "cause duplicate charges, so human review is mandatory."
            ),
        )

    # Hard business-rule rejection requires escalation.
    if failure_type == FailureType.BUSINESS_REJECT:
        return RiskAssessment(
            risk_level=RiskLevel.HIGH,
            automatic_recovery_allowed=False,
            recommended_action=(
                "Escalate the rejection for business or operator review."
            ),
            rationale=(
                "The order violated a business rule. Retrying without "
                "resolving the underlying condition is unsafe."
            ),
        )

    # Transient failures qualify for low risk only when retry safety
    # has supporting evidence.
    if failure_type in POTENTIALLY_RETRYABLE_FAILURES:
        if _has_valid_retry_safety_evidence(
            incident,
            events,
            evidence_summary,
        ):
            return RiskAssessment(
                risk_level=RiskLevel.LOW,
                automatic_recovery_allowed=True,
                recommended_action=(
                    "Retry with exponential backoff, subject to the "
                    "backend's retry limits and verification."
                ),
                rationale=(
                    "The failure is potentially transient and an "
                    "idempotency key is recorded. Confirm that the "
                    "operation is safe to repeat before execution."
                ),
            )

        return RiskAssessment(
            risk_level=RiskLevel.MEDIUM,
            automatic_recovery_allowed=False,
            recommended_action=(
                "Verify the previous operation's outcome and retry "
                "safety before recommending recovery."
            ),
            rationale=(
                "The failure may be transient, but sufficient evidence "
                "for safe automatic retry is unavailable."
            ),
        )

    # All other failure types require review or correction before recovery.
    return RiskAssessment(
        risk_level=diagnosis_rule.risk_level,
        automatic_recovery_allowed=False,
        recommended_action=diagnosis_rule.recommended_action,
        rationale=(
            f"Automatic recovery is not permitted for "
            f"{failure_type.value} by this risk policy. "
            f"{diagnosis_rule.reasoning}"
        ),
    )
