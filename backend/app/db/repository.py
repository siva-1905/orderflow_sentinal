from datetime import datetime
from enum import Enum
from typing import List, Optional, Tuple

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.db.models import AuditRow, EventRow, IncidentRow, RecoveryActionRow, ResolutionRow
from contracts.models import Incident, OrderEvent

EVENT_COLUMNS = {column.name for column in EventRow.__table__.columns}
INCIDENT_COLUMNS = {column.name for column in IncidentRow.__table__.columns}
PROTECTED_INCIDENT_FIELDS = {"id", "version", "created_at", "updated_at"}


def _plain(value):
    return value.value if isinstance(value, Enum) else value


# ---------------------------------------------------------------- events
def add_event(db: Session, event) -> Tuple[EventRow, bool]:
    """Store an event. Returns (row, created). Re-posting an event_id is a no-op."""
    existing = db.get(EventRow, event.event_id)
    if existing is not None:
        return existing, False
    data = {k: _plain(v) for k, v in event.model_dump().items() if k in EVENT_COLUMNS}
    row = EventRow(**data)
    db.add(row)
    try:
        db.commit()
    except IntegrityError:  # two requests raced on the same event_id
        db.rollback()
        return db.get(EventRow, event.event_id), False
    return row, True


def list_events(
    db: Session,
    order_id: Optional[str] = None,
    service=None,
    limit: Optional[int] = None,
) -> List[EventRow]:
    query = select(EventRow).order_by(EventRow.timestamp, EventRow.event_id)
    if order_id:
        query = query.where(EventRow.order_id == order_id)
    if service:
        query = query.where(EventRow.service == _plain(service))
    if limit:
        query = query.limit(limit)
    return list(db.scalars(query))


def count_events(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(EventRow)) or 0


def event_from_row(row: EventRow) -> OrderEvent:
    """Turn a stored row back into the API model, so response shapes never change."""
    return OrderEvent.model_validate(row, from_attributes=True)


# ------------------------------------------------------------- incidents
def parse_incident_id(incident_id: str) -> Optional[int]:
    """'INC-0007' -> 7. Anything that isn't in that format -> None."""
    if incident_id.startswith("INC-") and incident_id[4:].isdigit():
        return int(incident_id[4:])
    return None


def incident_from_row(row: IncidentRow) -> Incident:
    return Incident.model_validate(row, from_attributes=True)


def create_incident(db: Session, created_at: datetime, **fields) -> IncidentRow:
    data = {
        k: _plain(v)
        for k, v in fields.items()
        if k in INCIDENT_COLUMNS and k not in PROTECTED_INCIDENT_FIELDS
    }
    data.setdefault("status", "detected")
    data.setdefault("evidence", [])
    row = IncidentRow(version=1, created_at=created_at, updated_at=created_at, **data)
    db.add(row)
    db.commit()
    return row


def get_incident(db: Session, incident_id: str) -> Optional[IncidentRow]:
    number = parse_incident_id(incident_id)
    return db.get(IncidentRow, number) if number is not None else None


def list_incidents(
    db: Session, status=None, order_id: Optional[str] = None
) -> List[IncidentRow]:
    query = select(IncidentRow).order_by(IncidentRow.id)
    if status:
        query = query.where(IncidentRow.status == _plain(status))
    if order_id:
        query = query.where(IncidentRow.order_id == order_id)
    return list(db.scalars(query))


def update_incident(
    db: Session, row: IncidentRow, updated_at: datetime, **changes
) -> IncidentRow:
    for key, value in changes.items():
        if key not in INCIDENT_COLUMNS or key in PROTECTED_INCIDENT_FIELDS:
            raise ValueError(f"cannot update incident field '{key}'")
        setattr(row, key, _plain(value))
    row.version += 1
    row.updated_at = updated_at
    db.commit()
    return row


def clear_incident_data(db: Session) -> None:
    """Used by /dev/seed. Events are deliberately left alone."""
    for model in (AuditRow, RecoveryActionRow, IncidentRow):
        db.execute(delete(model))
    db.commit()


# ----------------------------------------------------------------- audit
def append_audit(
    db: Session, incident_id: str, time: datetime, actor: str, action: str, detail: str = ""
) -> None:
    number = parse_incident_id(incident_id)
    db.add(AuditRow(incident_id=number, time=time, actor=actor, action=action, detail=detail))
    db.commit()


def list_audit(db: Session, incident_id: str) -> List[dict]:
    number = parse_incident_id(incident_id)
    if number is None:
        return []
    rows = db.scalars(
        select(AuditRow).where(AuditRow.incident_id == number).order_by(AuditRow.id)
    )
    return [
        {"time": r.time.isoformat(), "actor": r.actor, "action": r.action, "detail": r.detail}
        for r in rows
    ]

# ------------------------------------------------------- recovery actions
def _action_dict(row: RecoveryActionRow) -> dict:
    """Same shape the old in-memory list held, so existing rules and tests still work."""
    incident_id = f"INC-{row.incident_id:04d}"
    return {
        "action_type": row.action_type,
        "attempt_number": row.attempt_number,
        "automatic": row.automatic,
        "result": row.result,
        "verified": row.verified,
        "idempotency_key": row.idempotency_key,
        "notes": row.notes,
        "action_id": f"ACT-{incident_id[-4:]}-{row.attempt_number}",
        "incident_id": incident_id,
        "recorded_at": row.recorded_at.isoformat(),
    }


def add_recovery_action(
    db: Session,
    incident_id: str,
    recorded_at: datetime,
    *,
    action_type,
    attempt_number: int,
    automatic: bool,
    result,
    verified: bool = False,
    idempotency_key: Optional[str] = None,
    notes: Optional[str] = None,
) -> dict:
    number = parse_incident_id(incident_id)
    if number is None:
        raise ValueError(f"bad incident id '{incident_id}'")
    row = RecoveryActionRow(
        incident_id=number,
        action_type=_plain(action_type),
        attempt_number=attempt_number,
        automatic=automatic,
        result=_plain(result),
        verified=verified,
        idempotency_key=idempotency_key,
        notes=notes,
        recorded_at=recorded_at,
    )
    db.add(row)
    db.commit()
    return _action_dict(row)


def list_recovery_actions(db: Session, incident_id: str) -> List[dict]:
    number = parse_incident_id(incident_id)
    if number is None:
        return []
    rows = db.scalars(
        select(RecoveryActionRow)
        .where(RecoveryActionRow.incident_id == number)
        .order_by(RecoveryActionRow.attempt_number, RecoveryActionRow.id)
    )
    return [_action_dict(r) for r in rows]

def mark_recovery_verified(
    db: Session, incident_id: str, attempt_number: int
) -> Optional[dict]:
    """Set verified=True on one attempt. Returns the action dict, or None if not found."""
    number = parse_incident_id(incident_id)
    if number is None:
        return None
    row = db.scalars(
        select(RecoveryActionRow).where(
            RecoveryActionRow.incident_id == number,
            RecoveryActionRow.attempt_number == attempt_number,
        )
    ).first()
    if row is None:
        return None
    row.verified = True
    db.commit()
    return _action_dict(row)

# ----------------------------------------------------------- resolutions
def _resolution_dict(row: ResolutionRow) -> dict:
    return {
        "failure_type": row.failure_type,
        "failing_service": row.failing_service,
        "action_type": row.action_type,
        "notes": row.notes,
        "source_incident_id": f"INC-{row.source_incident_id:04d}",
        "times_used": row.times_used,
    }


def get_resolution(db: Session, failure_type, failing_service) -> Optional[dict]:
    row = db.scalars(
        select(ResolutionRow).where(
            ResolutionRow.failure_type == _plain(failure_type),
            ResolutionRow.failing_service == _plain(failing_service),
        )
    ).first()
    return _resolution_dict(row) if row else None


def save_resolution(
    db: Session,
    created_at: datetime,
    *,
    failure_type,
    failing_service,
    action_type,
    notes: Optional[str],
    source_incident_id: str,
) -> bool:
    """Keep the first human resolution for a failure type and service. True if saved."""
    number = parse_incident_id(source_incident_id)
    if number is None:
        raise ValueError(f"bad incident id '{source_incident_id}'")
    if get_resolution(db, failure_type, failing_service) is not None:
        return False
    db.add(
        ResolutionRow(
            failure_type=_plain(failure_type),
            failing_service=_plain(failing_service),
            action_type=_plain(action_type),
            notes=notes,
            source_incident_id=number,
            created_at=created_at,
        )
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return False
    return True


def mark_resolution_used(db: Session, failure_type, failing_service) -> None:
    row = db.scalars(
        select(ResolutionRow).where(
            ResolutionRow.failure_type == _plain(failure_type),
            ResolutionRow.failing_service == _plain(failing_service),
        )
    ).first()
    if row is not None:
        row.times_used += 1
        db.commit()

def list_resolutions(db: Session) -> List[dict]:
    rows = db.scalars(select(ResolutionRow).order_by(ResolutionRow.id))
    return [_resolution_dict(r) for r in rows]


def _human_verified_success(actions) -> bool:
    return any(
        (not a.get("automatic")) and _plain(a.get("result")) == "success" and a.get("verified")
        for a in actions
    )


def _any_verified_success(actions) -> bool:
    return any(_plain(a.get("result")) == "success" and a.get("verified") for a in actions)


def count_human_payment_resolutions(db: Session, risk) -> int:
    """Resolved uncertain-payment incidents at this risk level that a person fixed and verified."""
    if risk is None:
        return 0
    total = 0
    for row in list_incidents(db, status="resolved"):
        if _plain(row.failure_type) != "payment_uncertain":
            continue
        if _plain(row.risk_level) != _plain(risk):
            continue
        if _human_verified_success(list_recovery_actions(db, row.incident_id)):
            total += 1
    return total


def order_has_verified_payment_recovery(db: Session, order_id: str, except_incident_id: str) -> bool:
    """True if another uncertain-payment incident on this order already has a verified recovery."""
    for row in list_incidents(db, order_id=order_id):
        if row.incident_id == except_incident_id:
            continue
        if _plain(row.failure_type) != "payment_uncertain":
            continue
        if _any_verified_success(list_recovery_actions(db, row.incident_id)):
            return True
    return False
