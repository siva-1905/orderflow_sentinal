import pytest
from pydantic import ValidationError

from contracts.models import OrderEvent


def valid_event() -> dict:
    return {
        "event_id": "EVT-0001",
        "order_id": "ORD-1025",
        "service": "provisioning",
        "status_code": 504,
        "latency_ms": 30000,
        "timestamp": "2026-11-30T10:00:00Z",
    }


def test_valid_event_is_accepted():
    event = OrderEvent(**valid_event())
    assert event.service.value == "provisioning"
    assert event.retry_count == 0


def test_unknown_service_is_rejected():
    data = valid_event()
    data["service"] = "provisoning"
    with pytest.raises(ValidationError):
        OrderEvent(**data)


def test_bad_order_id_is_rejected():
    data = valid_event()
    data["order_id"] = "1025"
    with pytest.raises(ValidationError):
        OrderEvent(**data)


def test_timestamp_without_timezone_is_rejected():
    data = valid_event()
    data["timestamp"] = "2026-11-30T10:00:00"
    with pytest.raises(ValidationError):
        OrderEvent(**data)