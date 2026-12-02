from fastapi.testclient import TestClient

from backend.app.db import repository
from backend.app.db.database import SessionLocal
from backend.app.main import app

client = TestClient(app)


def event(event_id, latency=90, order_id="ORD-9001"):
    return {
        "event_id": event_id,
        "order_id": order_id,
        "service": "provisioning",
        "status_code": 200,
        "latency_ms": latency,
        "timestamp": "2026-12-01T10:00:00+00:00",
    }


def test_duplicate_event_keeps_first_copy():
    first = client.post("/events", json=event("EVT-9001", latency=90))
    second = client.post("/events", json=event("EVT-9001", latency=500))
    assert first.status_code == 201 and second.status_code == 201
    stored = client.get("/events", params={"order_id": "ORD-9001"}).json()
    assert len(stored) == 1
    assert stored[0]["latency_ms"] == 90


def test_event_is_really_in_the_database():
    client.post("/events", json=event("EVT-9002"))
    with SessionLocal() as db:  # a brand-new session, not the request's
        ids = [row.event_id for row in repository.list_events(db)]
    assert ids == ["EVT-9002"]


def test_metrics_count_stored_events():
    client.post("/events", json=event("EVT-9003"))
    client.post("/events", json=event("EVT-9004"))
    assert client.get("/metrics/summary").json()["total_events"] == 2
