from typing import Dict, Set

from backend.app.errors import ApiError
from contracts.enums import IncidentStatus

S = IncidentStatus

ALLOWED_TRANSITIONS: Dict[IncidentStatus, Set[IncidentStatus]] = {
    S.DETECTED: {S.DIAGNOSED, S.AWAITING_APPROVAL, S.ESCALATED},
    S.DIAGNOSED: {S.RECOVERING, S.ESCALATED},
    S.AWAITING_APPROVAL: {S.RECOVERING, S.ESCALATED},
    S.RECOVERING: {S.RESOLVED, S.ESCALATED},
    S.RESOLVED: set(),
    S.ESCALATED: set(),
}


def can_transition(current: IncidentStatus, new: IncidentStatus) -> bool:
    return new in ALLOWED_TRANSITIONS[current]


def ensure_transition(current: IncidentStatus, new: IncidentStatus) -> None:
    if not can_transition(current, new):
        raise ApiError(
            409,
            "illegal_transition",
            f"cannot move incident from '{current.value}' to '{new.value}'",
        )
