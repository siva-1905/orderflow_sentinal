"""Turns a list of order events into incidents (IncidentCreate objects)."""
from typing import Dict, List, Tuple

from contracts.enums import Service
from contracts.models import IncidentCreate, OrderEvent
from detection.rules import REPEATED_FAILURE_COUNT, Classification, classify_event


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