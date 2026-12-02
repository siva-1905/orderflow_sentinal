from datetime import datetime, timezone

import pytest
from sqlalchemy.exc import IntegrityError

from backend.app.db import repository
from backend.app.db.database import SessionLocal


def make_incident(db):
    row = repository.create_incident(
        db,
        datetime.now(timezone.utc),
        order_id="ORD-5001",
        category="api_error",
        failure_type="gateway_timeout",
        failing_service="provisioning",
        evidence=["test"],
    )
    return f"INC-{row.id:04d}"


def add(db, incident_id, attempt, key=None, automatic=True):
    return repository.add_recovery_action(
        db,
        incident_id,
        datetime.now(timezone.utc),
        action_type="retry",
        attempt_number=attempt,
        automatic=automatic,
        result="failed",
        idempotency_key=key,
    )


def test_stored_action_has_the_same_shape_as_before():
    with SessionLocal() as db:
        incident_id = make_incident(db)
        action = add(db, incident_id, 1, key="k1")
    assert set(action) == {
        "action_type", "attempt_number", "automatic", "result", "verified",
        "idempotency_key", "notes", "action_id", "incident_id", "recorded_at",
    }
    assert action["incident_id"] == incident_id
    assert action["action_id"] == f"ACT-{incident_id[-4:]}-1"
    assert action["verified"] is False
    assert action["idempotency_key"] == "k1"


def test_list_is_ordered_and_safe_for_unknown_ids():
    with SessionLocal() as db:
        incident_id = make_incident(db)
        add(db, incident_id, 1)
        add(db, incident_id, 2)
        listed = repository.list_recovery_actions(db, incident_id)
        assert [a["attempt_number"] for a in listed] == [1, 2]
        assert repository.list_recovery_actions(db, "INC-9999") == []
        assert repository.list_recovery_actions(db, "not-an-id") == []


def test_database_refuses_a_second_action_with_the_same_key():
    with SessionLocal() as db:
        incident_id = make_incident(db)
        add(db, incident_id, 1, key="same")
        with pytest.raises(IntegrityError):
            add(db, incident_id, 2, key="same")


def test_actions_without_a_key_are_allowed_many_times():
    with SessionLocal() as db:
        incident_id = make_incident(db)
        add(db, incident_id, 1)
        add(db, incident_id, 2)
        assert len(repository.list_recovery_actions(db, incident_id)) == 2

def test_database_refuses_a_repeated_attempt_number():
    with SessionLocal() as db:
        incident_id = make_incident(db)
        add(db, incident_id, 1)
        with pytest.raises(IntegrityError):
            add(db, incident_id, 1)