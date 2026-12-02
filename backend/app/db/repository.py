from enum import Enum
from typing import List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.db.models import EventRow
from contracts.models import OrderEvent

EVENT_COLUMNS = {column.name for column in EventRow.__table__.columns}


def _plain(value):
    return value.value if isinstance(value, Enum) else value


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