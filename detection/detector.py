"""Turns a list of order events into incidents (IncidentCreate objects)."""
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from contracts.enums import FailureCategory, FailureType, Service
from contracts.models import IncidentCreate, OrderEvent
from detection.rules import (
    REPEATED_FAILURE_COUNT,
    SLA_DELAY_SECONDS,
    Classification,
    classify_event,
    find_sla_delay,
)


def detect_failures(events: List[OrderEvent]) -> List[IncidentCreate]:
    """One incident per (order, failing service), however many events failed.

    This also prevents duplicate incidents when the same order fails again
    and again. Several failures add a "repeated failure" line to the evidence.
    """
    ordered = sorted(events, key=lambda e: e.timestamp)

    failures: Dict[Tuple[str, Service], List[Tuple[OrderEvent, Classification]]] = {}
    healthy: Dict[str, List[str]] = {}

    for event in ordered:
        result = classify_event(event)
        if result is None:
            names = healthy.setdefault(event.order_id, [])
            if event.service.value not in names:
                names.append(event.service.value)
        else:
            failures.setdefault((event.order_id, event.service), []).append((event, result))

    incidents: List[IncidentCreate] = []
    for (order_id, service), items in failures.items():
        _, last = items[-1]
        evidence = [
            f"{e.timestamp.isoformat()} {e.service.value}: {c.reason} "
            f"(status={e.status_code}, latency={e.latency_ms} ms)"
            for e, c in items
        ]
        if len(items) >= REPEATED_FAILURE_COUNT:
            evidence.append(
                f"repeated failure: {service.value} failed {len(items)} times for {order_id}"
            )
        ok = healthy.get(order_id, [])
        if ok:
            evidence.append(f"succeeded before the failure: {', '.join(ok)}")

        incidents.append(
            IncidentCreate(
                order_id=order_id,
                category=last.category,
                failure_type=last.failure_type,
                failing_service=service,
                evidence=evidence,
            )
        )
    return incidents


def detect_sla_delays(
    events: List[OrderEvent], now: Optional[datetime] = None
) -> List[IncidentCreate]:
    """One incident for every order that is stuck waiting for its next stage.

    `now` can be passed in for testing; by default the current UTC time is used.
    """
    now = now or datetime.now(timezone.utc)

    by_order: Dict[str, List[OrderEvent]] = {}
    for event in events:
        by_order.setdefault(event.order_id, []).append(event)

    incidents: List[IncidentCreate] = []
    for order_id, order_events in by_order.items():
        delay = find_sla_delay(order_events, now)
        if delay is None:
            continue
        incidents.append(
            IncidentCreate(
                order_id=order_id,
                category=FailureCategory.ORDER_DELAY,
                failure_type=FailureType.SLA_DELAY,
                failing_service=delay.waiting_for,
                evidence=[
                    f"no event for {delay.waited_seconds} s after "
                    f"{delay.last_service.value} at {delay.last_time.isoformat()} "
                    f"(SLA limit {SLA_DELAY_SECONDS} s)",
                    f"order is waiting for stage: {delay.waiting_for.value}",
                    f"completed stages: {', '.join(delay.completed)}",
                ],
            )
        )
    return incidents


def detect_all(
    events: List[OrderEvent], now: Optional[datetime] = None
) -> List[IncidentCreate]:
    """Failure incidents plus SLA delay incidents."""
    return detect_failures(events) + detect_sla_delays(events, now)