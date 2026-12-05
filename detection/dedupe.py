"""Stops the detector from creating the same incident twice.

POST /incidents does not dedupe, so the detector checks what the backend
already has. An incident counts as a duplicate when order_id, failing service
and failure type all match an existing incident, whatever its status. The
status is ignored on purpose: after an incident is resolved, the old failed
event is still stored, and without this the next loop would re-detect it.
"""
from typing import Iterable, List, Set, Tuple

import httpx

from contracts.models import IncidentCreate

Key = Tuple[str, str, str]


def key_of(incident: IncidentCreate) -> Key:
    return (incident.order_id, incident.failing_service.value, incident.failure_type.value)


def existing_keys(base_url: str) -> Set[Key]:
    """Read GET /incidents and return the key of every incident it holds."""
    response = httpx.get(f"{base_url}/incidents", timeout=10)
    response.raise_for_status()
    return {(i["order_id"], i["failing_service"], i["failure_type"]) for i in response.json()}


def only_new(incidents: Iterable[IncidentCreate], known_keys: Iterable[Key]) -> List[IncidentCreate]:
    """Keep incidents that are not in known_keys. Repeats inside the list are dropped too."""
    seen = set(known_keys)
    fresh: List[IncidentCreate] = []
    for incident in incidents:
        key = key_of(incident)
        if key in seen:
            continue
        seen.add(key)
        fresh.append(incident)
    return fresh