
"""Failure-specific diagnosis rules for OrderFlow Sentinel.

This module provides deterministic baseline rules for identifying probable
root causes and recommending appropriate next steps.

It does not calculate confidence, perform detailed event correlation, or
execute recovery actions.
"""

from dataclasses import dataclass
from typing import Dict

from contracts.enums import FailureType, RiskLevel


@dataclass(frozen=True)
class DiagnosisRule:
    """Represents a baseline diagnosis rule for a failure type.

    Attributes:
        root_cause: Probable explanation of the failure.
        recommended_action: Suggested next step.
        risk_level: Baseline risk classification.
        reasoning: Explanation supporting the diagnosis.
        retry_condition: Safety condition that must be satisfied before retry.
    """

    root_cause: str
    recommended_action: str
    risk_level: RiskLevel
    reasoning: str
    retry_condition: str


DIAGNOSIS_RULES: Dict[FailureType, DiagnosisRule] = {
    FailureType.GATEWAY_TIMEOUT: DiagnosisRule(
        root_cause=(
            "The gateway did not receive a response from the downstream service "
            "within the expected time."
        ),
        recommended_action=(
            "Retry with exponential backoff after verifying that the operation "
            "is safe to retry."
        ),
        risk_level=RiskLevel.MEDIUM,
        reasoning=(
            "Gateway timeouts can result from temporary network issues, "
            "downstream service unavailability, or processing delays."
        ),
        retry_condition=(
            "Retry only when idempotency or the operation's safe-retry "
            "behaviour has been established."
        ),
    ),

    FailureType.REQUEST_TIMEOUT: DiagnosisRule(
        root_cause=(
            "The service response exceeded the expected response-time limit "
            "or the request timed out."
        ),
        recommended_action=(
            "Investigate service latency and retry only if the operation "
            "is safe to repeat."
        ),
        risk_level=RiskLevel.MEDIUM,
        reasoning=(
            "A timeout or unusually slow response may indicate service "
            "overload, network latency, or a downstream dependency issue."
        ),
        retry_condition=(
            "Confirm the previous request outcome and verify safe-retry "
            "behaviour before retrying."
        ),
    ),

    FailureType.SERVER_ERROR: DiagnosisRule(
        root_cause=(
            "The service encountered an internal server error while "
            "processing the request."
        ),
        recommended_action=(
            "Retry with exponential backoff if the operation is safe to repeat."
        ),
        risk_level=RiskLevel.MEDIUM,
        reasoning=(
            "HTTP 5xx responses generally indicate a server-side failure "
            "that may be temporary or caused by a downstream dependency."
        ),
        retry_condition=(
            "Retry only after confirming that the operation is idempotent "
            "or otherwise safe to repeat."
        ),
    ),

    FailureType.RATE_LIMITED: DiagnosisRule(
        root_cause=(
            "The service rejected the request because its rate limit "
            "was exceeded."
        ),
        recommended_action=(
            "Apply throttling and retry after an appropriate delay. "
            "Consider an alternate route if available."
        ),
        risk_level=RiskLevel.MEDIUM,
        reasoning=(
            "HTTP 429 indicates that the service is receiving requests "
            "beyond its permitted rate."
        ),
        retry_condition=(
            "Respect the service's retry interval or Retry-After value "
            "before sending another request."
        ),
    ),

    FailureType.AUTH_ERROR: DiagnosisRule(
        root_cause=(
            "The request failed because authentication or authorization "
            "was unsuccessful."
        ),
        recommended_action=(
            "Verify credentials and permissions. Refresh the access token "
            "if applicable, then retry after validation."
        ),
        risk_level=RiskLevel.MEDIUM,
        reasoning=(
            "Authentication failures may result from expired tokens, "
            "invalid credentials, or insufficient permissions."
        ),
        retry_condition=(
            "Do not repeatedly retry with invalid credentials. "
            "Validate refreshed credentials before retrying."
        ),
    ),

    FailureType.SCHEMA_MISMATCH: DiagnosisRule(
        root_cause=(
            "The request or response does not match the expected API "
            "schema or contract."
        ),
        recommended_action=(
            "Inspect the API contract and correct the incompatible "
            "request or response fields."
        ),
        risk_level=RiskLevel.MEDIUM,
        reasoning=(
            "A schema mismatch can occur when services use incompatible "
            "field names, data types, formats, or required fields."
        ),
        retry_condition=(
            "Do not retry the unchanged request. Correct and validate "
            "the schema before resubmission."
        ),
    ),

    FailureType.MALFORMED_RESPONSE: DiagnosisRule(
        root_cause=(
            "The downstream service returned a malformed or unexpected "
            "response."
        ),
        recommended_action=(
            "Validate the response format and investigate the downstream "
            "service before proceeding."
        ),
        risk_level=RiskLevel.MEDIUM,
        reasoning=(
            "An invalid response may indicate a service defect, "
            "serialization issue, or unexpected API behaviour."
        ),
        retry_condition=(
            "Verify the outcome of the original request before retrying, "
            "especially if it may have caused a state change."
        ),
    ),

    FailureType.PAYMENT_UNCERTAIN: DiagnosisRule(
        root_cause=(
            "The payment request timed out or failed without confirmation "
            "of whether the transaction was completed."
        ),
        recommended_action=(
            "Escalate for payment reconciliation. Verify the transaction "
            "status before taking further action."
        ),
        risk_level=RiskLevel.HIGH,
        reasoning=(
            "The payment outcome is unknown. Retrying without reconciliation "
            "could result in duplicate charges."
        ),
        retry_condition=(
            "Automatic retry is strictly prohibited. Reconcile the payment "
            "outcome before considering any further transaction."
        ),
    ),

    FailureType.SLA_DELAY: DiagnosisRule(
        root_cause=(
            "The order processing stage exceeded its expected "
            "service-level agreement."
        ),
        recommended_action=(
            "Identify the delayed processing stage, inspect service "
            "latency, and notify the operator."
        ),
        risk_level=RiskLevel.MEDIUM,
        reasoning=(
            "An SLA delay may be caused by service bottlenecks, queue "
            "backlogs, or slow downstream dependencies."
        ),
        retry_condition=(
            "Do not retry solely because an order is delayed. "
            "Identify the bottleneck and verify the order state first."
        ),
    ),

    FailureType.MISSING_EVENT: DiagnosisRule(
        root_cause=(
            "An expected order lifecycle event was not received "
            "within the expected time."
        ),
        recommended_action=(
            "Inspect event delivery, callback processing, and message "
            "queue status. Escalate if the event cannot be recovered."
        ),
        risk_level=RiskLevel.MEDIUM,
        reasoning=(
            "Missing events may result from message delivery failures, "
            "stalled callbacks, or downstream processing issues."
        ),
        retry_condition=(
            "Check whether the event or corresponding operation was "
            "already processed before replaying it."
        ),
    ),

    FailureType.VALIDATION_REJECT: DiagnosisRule(
        root_cause=(
            "The request was rejected because one or more input fields "
            "failed validation."
        ),
        recommended_action=(
            "Identify the invalid fields, correct or normalize the data, "
            "and resubmit after validation."
        ),
        risk_level=RiskLevel.MEDIUM,
        reasoning=(
            "Validation failures commonly result from missing fields, "
            "invalid formats, or incorrect input values."
        ),
        retry_condition=(
            "Do not retry the unchanged request. Correct the validation "
            "issue and verify the updated data before resubmission."
        ),
    ),

    FailureType.BUSINESS_REJECT: DiagnosisRule(
        root_cause=(
            "The order was rejected because it violated a business "
            "rule or eligibility condition."
        ),
        recommended_action=(
            "Escalate the incident with the rejection details "
            "for business or operator review."
        ),
        risk_level=RiskLevel.HIGH,
        reasoning=(
            "Business-rule rejections may involve inventory, credit, "
            "payment, or other business constraints."
        ),
        retry_condition=(
            "Do not automatically retry. A business rule must be "
            "reviewed and resolved before resubmission."
        ),
    ),

    FailureType.DUPLICATE_CONFLICT: DiagnosisRule(
        root_cause=(
            "The request conflicts with an existing order or previously "
            "processed operation."
        ),
        recommended_action=(
            "Check the existing order state and verify whether the "
            "original operation was already completed."
        ),
        risk_level=RiskLevel.MEDIUM,
        reasoning=(
            "A duplicate conflict may indicate repeated submissions, "
            "an existing transaction, or an idempotency conflict."
        ),
        retry_condition=(
            "Do not repeat the request until the existing order state "
            "and idempotency key have been checked."
        ),
    ),
}


def get_diagnosis_rule(failure_type: FailureType) -> DiagnosisRule:
    """Retrieve the diagnosis rule for a given failure type.

    Args:
        failure_type: Failure classification associated with the incident.

    Returns:
        The corresponding DiagnosisRule.

    Raises:
        ValueError: If no rule exists for the supplied failure type.
    """
    try:
        return DIAGNOSIS_RULES[failure_type]
    except KeyError as exc:
        raise ValueError(
            f"No diagnosis rule defined for failure type: {failure_type}"
        ) from exc


def get_supported_failure_types() -> tuple[FailureType, ...]:
    """Return all failure types supported by the diagnosis rules.

    Returns:
        A tuple containing all supported FailureType values.
    """
    return tuple(DIAGNOSIS_RULES.keys())
