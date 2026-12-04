from datetime import datetime, timezone

from backend.app.db import repository
from backend.app.db.database import SessionLocal


def save(db, source="INC-0001", action="retry", notes="fixed by hand"):
    return repository.save_resolution(
        db,
        datetime.now(timezone.utc),
        failure_type="gateway_timeout",
        failing_service="provisioning",
        action_type=action,
        notes=notes,
        source_incident_id=source,
    )


def test_saved_resolution_can_be_found():
    with SessionLocal() as db:
        assert save(db) is True
        found = repository.get_resolution(db, "gateway_timeout", "provisioning")
    assert found["action_type"] == "retry"
    assert found["notes"] == "fixed by hand"
    assert found["source_incident_id"] == "INC-0001"
    assert found["times_used"] == 0


def test_unknown_failure_has_no_resolution():
    with SessionLocal() as db:
        assert repository.get_resolution(db, "gateway_timeout", "provisioning") is None


def test_the_first_human_resolution_is_kept():
    with SessionLocal() as db:
        assert save(db, source="INC-0001", action="retry") is True
        assert save(db, source="INC-0002", action="escalate") is False
        found = repository.get_resolution(db, "gateway_timeout", "provisioning")
    assert found["action_type"] == "retry"
    assert found["source_incident_id"] == "INC-0001"


def test_using_a_resolution_is_counted():
    with SessionLocal() as db:
        save(db)
        repository.mark_resolution_used(db, "gateway_timeout", "provisioning")
        repository.mark_resolution_used(db, "gateway_timeout", "provisioning")
        found = repository.get_resolution(db, "gateway_timeout", "provisioning")
    assert found["times_used"] == 2