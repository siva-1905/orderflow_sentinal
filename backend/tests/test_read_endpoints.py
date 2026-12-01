from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def post_event(event_id, order_id, service, timestamp):
    return client.post(
        "/events",
        json={
            "event_id": event_id,
            "order_id": order_id,
            "service": service,
            "status_code": 200,
            "latency_ms": 120,
            "timestamp": timestamp,
        },
    )


def test_events_can_be_filtered_by_order():
    post_event("EVT-4001", "ORD-4001", "crm", "2026-11-30T10:00:00Z")
    post_event("EVT-4002", "ORD-4002", "crm", "2026-11-30T10:00:01Z")
    items = client.get("/events", params={"order_id": "ORD-4001"}).json()
    assert len(items) == 1
    assert items[0]["event_id"] == "EVT-4001"


def test_events_are_returned_in_time_order():
    post_event("EVT-4011", "ORD-4010", "oms", "2026-11-30T10:05:00Z")
    post_event("EVT-4012", "ORD-4010", "crm", "2026-11-30T10:00:00Z")
    items = client.get("/events", params={"order_id": "ORD-4010"}).json()
    assert [e["event_id"] for e in items] == ["EVT-4012", "EVT-4011"]


def test_bad_order_id_filter_returns_422():
    response = client.get("/events", params={"order_id": "1025"})
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


def test_timeline_lists_seen_and_missing_services():
    post_event("EVT-4021", "ORD-4020", "crm", "2026-11-30T10:00:00Z")
    post_event("EVT-4022", "ORD-4020", "provisioning", "2026-11-30T10:03:00Z")
    body = client.get("/orders/ORD-4020/timeline").json()
    assert body["event_count"] == 2
    assert body["services_seen"] == ["crm", "provisioning"]
    assert body["missing_services"] == ["oms", "inventory", "payment"]


def test_timeline_for_unknown_order_returns_404():
    response = client.get("/orders/ORD-4999/timeline")
    assert response.status_code == 404
    assert response.json()["code"] == "order_not_found"


def test_timeline_with_bad_order_id_returns_422():
    assert client.get("/orders/1025/timeline").status_code == 422


def test_metrics_count_an_auto_resolved_incident():
    client.post("/dev/seed")
    created = client.post(
        "/incidents",
        json={
            "order_id": "ORD-4030",
            "category": "api_error",
            "failure_type": "gateway_timeout",
            "failing_service": "provisioning",
            "evidence": ["HTTP 504"],
        },
    ).json()
    incident_id = created["incident_id"]
    client.post(
        f"/incidents/{incident_id}/diagnosis",
        json={
            "root_cause": "Gateway timeout",
            "confidence": 0.9,
            "evidence": [],
            "risk_level": "low",
            "recommended_action": "Retry",
        },
    )
    client.post(
        f"/incidents/{incident_id}/recovery",
        json={
            "action_type": "retry",
            "attempt_number": 1,
            "automatic": True,
            "result": "success",
            "verified": True,
        },
    )
    body = client.get("/metrics/summary").json()
    assert body["total_incidents"] == 4
    assert body["resolved_count"] == 1
    assert body["auto_resolved_count"] == 1
    assert body["auto_resolved_percent"] == 25.0
    assert body["incidents_by_status"]["resolved"] == 1
    assert body["mttr_seconds"] is not None
