from datetime import datetime, timezone

import pytest
from sqlalchemy.exc import IntegrityError

from backend.app.db.database import SessionLocal, init_db
from backend.app.db.models import EventRow, IncidentRow

init_db()


def make_event(event_id: str) -> EventRow:
    return EventRow(
        event_id=event_id,
        order_id="ORD-5001",
        service="crm",
        status_code=200,
        latency_ms=100,
        timestamp=datetime(2026, 11, 30, 10, 0, tzinfo=timezone.utc),
    )


def test_incident_roundtrip_keeps_code_evidence_and_timezone():
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        row = IncidentRow(
            order_id="ORD-5001",
            category="api_error",
            failure_type="gateway_timeout",
            failing_service="provisioning",
            evidence=["HTTP 504"],
            status="detected",
            created_at=now,
            updated_at=now,
        )
        db.add(row)
        db.commit()
        saved = db.get(IncidentRow, row.id)
        assert saved.incident_id.startswith("INC-")
        assert saved.evidence == ["HTTP 504"]
        assert saved.created_at.tzinfo is not None


def test_duplicate_event_id_is_rejected_by_the_database():
    with SessionLocal() as db:
        db.add(make_event("EVT-5001"))
        db.commit()
    with SessionLocal() as db:
        db.add(make_event("EVT-5001"))
        with pytest.raises(IntegrityError):
            db.commit()
