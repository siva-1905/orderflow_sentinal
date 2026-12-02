from fastapi.testclient import TestClient

from backend.app.db import repository
from backend.app.db.database import SessionLocal
from backend.app.main import app

client = TestClient(app)

NEW_INCIDENT = {
    "order_id": "ORD-4001",
    "category": "api_error",
    "failure_type": "gateway_timeout",
    "failing_service": "provisioning",
    "evidence": ["test"],
}

DIAGNOSIS = {
    "root_cause": "test cause",
    "confidence": 0.9,
    "evidence": [],
    "risk_level": "low",
    "recommended_action": "test action",
}


def test_created_incident_is_really_in_the_database():
    created = client.post("/incidents", json=NEW_INCIDENT).json()
    with SessionLocal() as db:  # a brand-new session, not the request's
        row = repository.get_incident(db, created["incident_id"])
    assert row is not None
    assert row.status == "detected"
    assert row.version == 1
    assert row.order_id == "ORD-4001"


def test_seed_numbering_statuses_and_next_id():
    client.post("/dev/seed")
    incidents = client.get("/incidents").json()
    assert [i["incident_id"] for i in incidents] == ["INC-0001", "INC-0002", "INC-0003"]
    assert [i["status"] for i in incidents] == ["detected", "escalated", "awaiting_approval"]
    new = client.post("/incidents", json=NEW_INCIDENT).json()
    assert new["incident_id"] == "INC-0004"


def test_diagnosis_updates_the_stored_row_and_audit():
    incident_id = client.post("/incidents", json=NEW_INCIDENT).json()["incident_id"]
    response = client.post(f"/incidents/{incident_id}/diagnosis", json=DIAGNOSIS)
    assert response.status_code == 200
    with SessionLocal() as db:
        row = repository.get_incident(db, incident_id)
        entries = repository.list_audit(db, incident_id)
    assert row.status == "diagnosed"
    assert row.version == 2
    assert row.risk_level == "low"
    assert [e["action"] for e in entries] == ["diagnosis_added"]


def test_status_filter_reads_from_the_database():
    client.post("/dev/seed")
    escalated = client.get("/incidents", params={"status": "escalated"}).json()
    assert [i["order_id"] for i in escalated] == ["ORD-1026"]


def test_unknown_incident_is_404():
    assert client.get("/incidents/INC-9999").status_code == 404
    assert client.get("/incidents/not-an-id").status_code == 404

def test_seed_resets_incidents_and_audit():
    client.post("/dev/seed")
    client.post("/incidents/INC-0001/diagnosis", json=DIAGNOSIS)
    assert len(client.get("/incidents/INC-0001/audit").json()) == 1
    client.post("/dev/seed")
    assert client.get("/incidents/INC-0001/audit").json() == []
    assert client.get("/incidents/INC-0001").json()["status"] == "detected"


def test_timeline_and_metrics_use_stored_incidents():
    client.post("/dev/seed")
    timeline = client.get("/orders/ORD-1025/timeline").json()
    assert timeline["incident_ids"] == ["INC-0001"]
    metrics = client.get("/metrics/summary").json()
    assert metrics["total_incidents"] == 3
    assert metrics["escalated_count"] == 1