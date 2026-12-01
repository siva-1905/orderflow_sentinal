import json
from datetime import datetime, timezone
from pathlib import Path

from contracts.enums import FailureCategory, FailureType, Service
from contracts.models import OrderEvent
from detection.detector import detect_failures
from detection.rules import classify_event

SAMPLE = Path(__file__).parent / "sample_events.json"


def make_event(service="provisioning", code=200, latency=100, order="ORD-1025", n=1):
    return OrderEvent(
        event_id=f"EVT-{n:04d}",
        order_id=order,
        service=service,
        status_code=code,
        latency_ms=latency,
        timestamp=datetime(2026, 12, 1, 10, 0, n, tzinfo=timezone.utc),
    )


def load_sample():
    return [OrderEvent.model_validate(x) for x in json.loads(SAMPLE.read_text(encoding="utf-8"))]


def test_healthy_event_is_not_a_failure():
    assert classify_event(make_event(code=200, latency=150)) is None


def test_provisioning_504_is_gateway_timeout():
    result = classify_event(make_event(code=504, latency=30000))
    assert result.failure_type == FailureType.GATEWAY_TIMEOUT
    assert result.category == FailureCategory.API_ERROR


def test_payment_timeout_is_payment_uncertain_not_a_plain_timeout():
    result = classify_event(make_event(service="payment", code=504, latency=30000))
    assert result.failure_type == FailureType.PAYMENT_UNCERTAIN


def test_server_error_503():
    assert classify_event(make_event(code=503)).failure_type == FailureType.SERVER_ERROR


def test_rate_limit_and_auth_errors():
    assert classify_event(make_event(code=429)).failure_type == FailureType.RATE_LIMITED
    assert classify_event(make_event(code=401)).failure_type == FailureType.AUTH_ERROR


def test_validation_reject_is_an_order_rejection():
    result = classify_event(make_event(service="oms", code=422))
    assert result.failure_type == FailureType.VALIDATION_REJECT
    assert result.category == FailureCategory.ORDER_REJECTION


def test_slow_but_successful_response_is_flagged():
    result = classify_event(make_event(code=200, latency=7200))
    assert result.failure_type == FailureType.REQUEST_TIMEOUT


def test_no_status_code_and_very_slow_is_a_timeout():
    result = classify_event(make_event(code=None, latency=20000))
    assert result.failure_type == FailureType.REQUEST_TIMEOUT


def test_ord_1025_incident_from_sample_data():
    incidents = detect_failures(load_sample())
    inc = next(i for i in incidents if i.order_id == "ORD-1025")
    assert inc.failure_type == FailureType.GATEWAY_TIMEOUT
    assert inc.failing_service == Service.PROVISIONING
    assert any("504" in line for line in inc.evidence)
    assert any("crm" in line and "payment" in line for line in inc.evidence)


def test_healthy_order_creates_no_incident():
    incidents = detect_failures(load_sample())
    assert all(i.order_id != "ORD-1030" for i in incidents)


def test_repeated_failure_gives_one_incident_with_a_repeat_note():
    incidents = detect_failures(load_sample())
    matches = [i for i in incidents if i.order_id == "ORD-1029"]
    assert len(matches) == 1
    assert any("repeated failure" in line for line in matches[0].evidence)


def test_sample_data_produces_five_incidents():
    assert len(detect_failures(load_sample())) == 5