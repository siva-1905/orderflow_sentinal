from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_valid_event_is_stored():
    payload = {
        "event_id": "EVT-0001",
        "order_id": "ORD-1025",
        "service": "provisioning",
        "status_code": 504,
        "latency_ms": 30000,
        "timestamp": "2026-11-30T10:00:00Z",
    }
    response = client.post("/events", json=payload)
    assert response.status_code == 201


def test_invalid_event_returns_422():
    response = client.post("/events", json={"order_id": "1025"})
    assert response.status_code == 422


def test_seed_then_list_and_filter():
    assert client.post("/dev/seed").json() == {"seeded": 3}
    assert len(client.get("/incidents").json()) == 3
    awaiting = client.get("/incidents", params={"status": "awaiting_approval"}).json()
    assert len(awaiting) == 1
    assert awaiting[0]["risk_level"] == "medium"


def test_unknown_incident_returns_404():
    response = client.get("/incidents/INC-9999")
    assert response.status_code == 404
    assert response.json()["code"] == "incident_not_found"


def test_validation_error_uses_standard_format():
    response = client.post("/events", json={"order_id": "1025"})
    body = response.json()
    assert response.status_code == 422
    assert body["code"] == "validation_error"
    assert "details" in body



def test_no_route_is_registered_twice():
    from collections import Counter

    counts = Counter(
        (method, route.path)
        for route in app.routes
        if hasattr(route, "methods")
        for method in route.methods
    )
    assert [key for key, n in counts.items() if n > 1] == []
