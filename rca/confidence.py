
"""Explainable confidence scoring for OrderFlow Sentinel RCA.

The scoring system uses deterministic evidence-based heuristics.
Scores are estimates of evidence strength, not calibrated probabilities.
"""

from typing import Sequence

from contracts.enums import FailureType
from contracts.models import Incident, OrderEvent
from rca.evidence import EvidenceSummary


# Initial heuristic weights. These can be adjusted after testing.
FAILURE_MATCH_WEIGHT = 0.30
ERROR_MESSAGE_WEIGHT = 0.20
REPEATED_FAILURE_WEIGHT = 0.20
RELATED_SERVICE_WEIGHT = 0.15
RETRY_HISTORY_WEIGHT = 0.15
CONTRADICTION_PENALTY = 0.20

MIN_CONFIDENCE = 0.0
MAX_CONFIDENCE = 1.0


HTTP_FAILURE_TYPES = {
    FailureType.GATEWAY_TIMEOUT,
    FailureType.REQUEST_TIMEOUT,
    FailureType.SERVER_ERROR,
    FailureType.RATE_LIMITED,
    FailureType.AUTH_ERROR,
    FailureType.VALIDATION_REJECT,
    FailureType.DUPLICATE_CONFLICT,
    FailureType.PAYMENT_UNCERTAIN,
}


def _matches_failure_type(
    incident: Incident,
    event: OrderEvent,
) -> bool:
    """Check whether an event directly supports the incident failure type.

    Args:
        incident: Incident being diagnosed.
        event: Related order event.

    Returns:
        True if the event contains a matching failure signal.
    """
    code = event.status_code
    failure_type = incident.failure_type

    if failure_type == FailureType.GATEWAY_TIMEOUT:
        return code == 504

    if failure_type == FailureType.REQUEST_TIMEOUT:
        return (
            code == 408
            or (code is None and event.latency_ms >= 10000)
            or (
                code is not None
                and 200 <= code < 300
                and event.latency_ms > 5000
            )
        )

    if failure_type == FailureType.SERVER_ERROR:
        return code is not None and 500 <= code <= 599

    if failure_type == FailureType.RATE_LIMITED:
        return code == 429

    if failure_type == FailureType.AUTH_ERROR:
        return code in (401, 403)

    if failure_type == FailureType.VALIDATION_REJECT:
        return code in (400, 422)

    if failure_type == FailureType.DUPLICATE_CONFLICT:
        return code == 409

    if failure_type == FailureType.PAYMENT_UNCERTAIN:
        return (
            event.service.value == "payment"
            and (
                code in (408, 504)
                or (code is None and event.latency_ms >= 10000)
            )
        )

    if failure_type == FailureType.SCHEMA_MISMATCH:
        message = (event.error_message or "").lower()
        return any(
            keyword in message
            for keyword in ("schema", "contract", "field", "payload")
        )

    if failure_type == FailureType.MALFORMED_RESPONSE:
        message = (event.error_message or "").lower()
        return any(
            keyword in message
            for keyword in ("malformed", "invalid response", "parse", "json")
        )

    if failure_type == FailureType.SLA_DELAY:
        return (
            event.latency_ms > 5000
            or "sla" in (event.error_message or "").lower()
        )

    if failure_type == FailureType.MISSING_EVENT:
        message = (event.error_message or "").lower()
        return any(
            keyword in message
            for keyword in ("missing event", "event not received", "callback")
        )

    if failure_type == FailureType.BUSINESS_REJECT:
        return (
            code is not None
            and 400 <= code <= 499
            and code not in (401, 403, 409, 429)
        )

    return False


def _has_matching_error_message(
    incident: Incident,
    events: Sequence[OrderEvent],
) -> bool:
    """Check whether error messages provide additional failure evidence.

    Args:
        incident: Incident being diagnosed.
        events: Related order events.

    Returns:
        True if a failing-service event contains an error message.
    """
    return any(
        event.service == incident.failing_service
        and bool(event.error_message and event.error_message.strip())
        for event in events
    )


def _has_retry_history(
    incident: Incident,
    events: Sequence[OrderEvent],
) -> bool:
    """Check whether the failing service has a recorded retry history.

    Args:
        incident: Incident being diagnosed.
        events: Related order events.

    Returns:
        True if any failing-service event has a retry count above zero.
    """
    return any(
        event.service == incident.failing_service
        and event.retry_count > 0
        for event in events
    )


def _has_contradictory_evidence(
    incident: Incident,
    events: Sequence[OrderEvent],
    matching_events: Sequence[OrderEvent],
) -> bool:
    """Identify evidence that conflicts with an HTTP failure diagnosis.

    This check is limited to failure types that normally require an HTTP
    failure signal. A successful but slow response is not treated as
    contradictory evidence for REQUEST_TIMEOUT.

    Args:
        incident: Incident being diagnosed.
        events: Related order events.
        matching_events: Events matching the incident failure type.

    Returns:
        True when available events contradict the expected failure signal.
    """
    if incident.failure_type not in HTTP_FAILURE_TYPES:
        return False

    failing_service_events = [
        event
        for event in events
        if event.service == incident.failing_service
    ]

    if not failing_service_events or matching_events:
        return False

    return all(
        event.status_code is not None
        and 200 <= event.status_code < 300
        and event.latency_ms <= 5000
        and not event.error_message
        for event in failing_service_events
    )


def calculate_confidence(
    incident: Incident,
    events: Sequence[OrderEvent],
    evidence_summary: EvidenceSummary,
) -> float:
    """Calculate an explainable confidence score for an incident diagnosis.

    Scoring contributions:
        - Matching failure evidence: +0.30
        - Supporting error message: +0.20
        - Repeated failure signals: +0.20
        - Successful related service events: +0.15
        - Recorded retry history: +0.15
        - Contradictory evidence: -0.20

    Args:
        incident: Incident being diagnosed.
        events: Related order events.
        evidence_summary: Evidence extracted by the evidence module.

    Returns:
        A confidence score between 0.0 and 1.0.

    Raises:
        ValueError: If any event belongs to a different order.
    """
    if any(event.order_id != incident.order_id for event in events):
        raise ValueError(
            f"All events must belong to incident order {incident.order_id}."
        )

    score = 0.0

    failing_service_events = [
        event
        for event in events
        if event.service == incident.failing_service
    ]

    matching_events = [
        event
        for event in failing_service_events
        if _matches_failure_type(incident, event)
    ]

    # 1. Direct evidence matching the failure classification.
    if matching_events:
        score += FAILURE_MATCH_WEIGHT

    # 2. Supporting error message from the failing service.
    if _has_matching_error_message(incident, events):
        score += ERROR_MESSAGE_WEIGHT

    # 3. Repeated failure signals from the failing service.
    if evidence_summary.failure_signal_count >= 2:
        score += REPEATED_FAILURE_WEIGHT

    # 4. Successful responses from other services support localization.
    if evidence_summary.successful_services:
        score += RELATED_SERVICE_WEIGHT

    # 5. Retry history provides additional evidence of recurring problems.
    if _has_retry_history(incident, events):
        score += RETRY_HISTORY_WEIGHT

    # 6. Reduce confidence when available evidence contradicts the incident.
    if _has_contradictory_evidence(
        incident,
        events,
        matching_events,
    ):
        score -= CONTRADICTION_PENALTY

    return round(
        max(MIN_CONFIDENCE, min(score, MAX_CONFIDENCE)),
        2,
    )
