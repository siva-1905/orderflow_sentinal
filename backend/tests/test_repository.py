from datetime import datetime, timezone

from backend.app.db import repository
from backend.app.db.database import SessionLocal


class FakeEvent:
    def __init__(self, event_id, order_id="ORD-1001", minute=0):
        self.event_id = event_id
        self.order_id = order_id
        self.timestamp = datetime(2026, 12, 1, 10, minute, tzinfo=timezone.utc)

    def model_dump(self):
        return {
            "event_id": self.event_id,
            "order_id": self.order_id,
            "service": "provisioning",
            "status_code": 200,
            "latency_ms": 120,
            "retry_count": 0,
            "idempotency_key": None,
            "error_message": None,
            "timestamp": self.timestamp,
        }


def test_add_event_stores_it():
    with SessionLocal() as db:
        row, created = repository.add_event(db, FakeEvent("EVT-1"))
        assert created is True
        assert row.event_id == "EVT-1"


def test_same_event_id_is_stored_once():
    with SessionLocal() as db:
        repository.add_event(db, FakeEvent("EVT-1"))
        _, created = repository.add_event(db, FakeEvent("EVT-1"))
        assert created is False
        assert len(repository.list_events(db)) == 1


def test_events_are_ordered_and_filtered_by_order():
    with SessionLocal() as db:
        repository.add_event(db, FakeEvent("EVT-2", minute=5))
        repository.add_event(db, FakeEvent("EVT-1", minute=1))
        repository.add_event(db, FakeEvent("EVT-3", order_id="ORD-2002", minute=3))
        ids = [e.event_id for e in repository.list_events(db, order_id="ORD-1001")]
        assert ids == ["EVT-1", "EVT-2"]


def test_timestamp_comes_back_timezone_aware():
    with SessionLocal() as db:
        repository.add_event(db, FakeEvent("EVT-1"))
        stored = repository.list_events(db)[0]
        assert stored.timestamp.tzinfo is not None
