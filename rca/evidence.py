
"""Evidence extraction and correlation for OrderFlow Sentinel RCA.

This module organizes incident evidence and related order events into a
structured summary for downstream root-cause analysis.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Sequence

from contracts.models import Incident, OrderEvent


SLOW_RESPONSE_MS = 5000


@dataclass(frozen=True)
class EvidenceSummary:
    """Structured evidence collected for an incident.

    Attributes:
        evidence: Human-readable evidence statements.
        total_event_count: Number of related events.
        failing_service_event_count: Number of events from the failing service.
        failure_signal_count: Number of failing-service events showing an
            HTTP error or elevated latency.
        successful_services: Services with at least one successful response.
        has_idempotency_key: Whether a related failing-service event contains
            an idempotency key.
        latest_event_timestamp: Timestamp of the latest related event.
    """

    evidence: tuple[str, ...]
    total_event_count: int
    failing_service_event_count: int
    failure_signal_count: int
    successful_services: tuple[str, ...]
    has_idempotency_key: bool
    latest_event_timestamp: datetime | None


def _is_successful_response(event: OrderEvent) -> bool:
    """Check whether an event represents a successful HTTP response.

    Args:
        event: Order event to inspect.

    Returns:
        True if the status code is in the HTTP 2xx range.
    """
    return (
        event.status_code is not None
        and 200 <= event.status_code < 300
    )


def _has_failure_signal(event: OrderEvent) -> bool:
    """Check whether an event contains an error or elevated latency.

    Args:
        event: Order event to inspect.

    Returns:
        True if the event has an HTTP error status or latency above
        the configured slow-response threshold.
    """
    has_http_error = (
        event.status_code is not None
        and event.status_code >= 400
    )
    has_elevated_latency = event.latency_ms > SLOW_RESPONSE_MS

    return has_http_error or has_elevated_latency


def _format_event_evidence(event: OrderEvent) -> list[str]:
    """Convert an order event into human-readable evidence statements.

    Args:
        event: Order event to describe.

    Returns:
        A list of evidence statements derived from the event.
    """
    statements = [
        (
            f"Service {event.service.value} recorded event "
            f"{event.event_id} at {event.timestamp.isoformat()}."
        )
    ]

    if event.status_code is not None:
        statements.append(
            f"{event.service.value} returned HTTP {event.status_code}."
        )

        if _is_successful_response(event) and event.latency_ms > SLOW_RESPONSE_MS:
            statements.append(
                f"{event.service.value} returned a successful HTTP response "
                f"but had elevated latency of {event.latency_ms} ms."
            )

    if event.latency_ms > SLOW_RESPONSE_MS:
        statements.append(
            f"{event.service.value} response latency was "
            f"{event.latency_ms} ms."
        )

    if event.error_message:
        statements.append(
            f"{event.service.value} error message: {event.error_message}"
        )

    if event.retry_count > 0:
        statements.append(
            f"{event.service.value} had {event.retry_count} retry attempt(s)."
        )

    if event.idempotency_key:
        statements.append(
            f"{event.service.value} event includes an idempotency key."
        )

    return statements


def analyze_evidence(
    incident: Incident,
    events: Sequence[OrderEvent],
) -> EvidenceSummary:
    """Collect and correlate evidence for an incident.

    All supplied events must belong to the incident's order. Events are
    processed chronologically to preserve the order journey.

    Args:
        incident: Incident requiring root-cause analysis.
        events: Events associated with the incident's order.

    Returns:
        An EvidenceSummary containing correlated evidence and event
        statistics.

    Raises:
        ValueError: If any supplied event belongs to a different order.
    """
    mismatched_events = [
        event.event_id
        for event in events
        if event.order_id != incident.order_id
    ]

    if mismatched_events:
        raise ValueError(
            f"Events do not belong to incident order {incident.order_id}. "
            f"Mismatched event IDs: {', '.join(mismatched_events)}"
        )

    ordered_events = sorted(events, key=lambda event: event.timestamp)

    evidence_statements: list[str] = list(incident.evidence)

    failing_service_events = [
        event
        for event in ordered_events
        if event.service == incident.failing_service
    ]

    failure_signal_count = sum(
        1
        for event in failing_service_events
        if _has_failure_signal(event)
    )

    successful_services = sorted(
        {
            event.service.value
            for event in ordered_events
            if event.service != incident.failing_service
            and _is_successful_response(event)
        }
    )

    has_idempotency_key = any(
        bool(event.idempotency_key)
        for event in failing_service_events
    )

    for event in ordered_events:
        evidence_statements.extend(_format_event_evidence(event))

    if successful_services:
        evidence_statements.append(
            "Successful responses were recorded from: "
            + ", ".join(successful_services)
            + "."
        )

    if failure_signal_count >= 2:
        evidence_statements.append(
            f"The failing service {incident.failing_service.value} "
            f"showed {failure_signal_count} events with HTTP errors "
            f"or elevated latency."
        )

    if not ordered_events:
        evidence_statements.append(
            "No related order events were available for analysis."
        )

    # Remove duplicate statements while preserving their original order.
    unique_evidence = tuple(dict.fromkeys(evidence_statements))

    latest_event_timestamp = (
        ordered_events[-1].timestamp if ordered_events else None
    )

    return EvidenceSummary(
        evidence=unique_evidence,
        total_event_count=len(ordered_events),
        failing_service_event_count=len(failing_service_events),
        failure_signal_count=failure_signal_count,
        successful_services=tuple(successful_services),
        has_idempotency_key=has_idempotency_key,
        latest_event_timestamp=latest_event_timestamp,
    )
