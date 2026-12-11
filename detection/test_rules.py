import json
from datetime import datetime, timezone
from pathlib import Path

from contracts.enums import FailureCategory, FailureType, Service
from contracts.models import OrderEvent
from detection.detector import detect_all, detect_failures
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
    

# ---------- SLA delay (stuck order) tests ----------
NOW = datetime(2026, 12, 1, 10, 30, 0, tzinfo=timezone.utc)


def stuck_events():
    """ORD-2001 finished crm, oms and inventory, then nothing happened."""
    return [
        make_event(service="crm", order="ORD-2001", n=1),
        make_event(service="oms", order="ORD-2001", n=2),
        make_event(service="inventory", order="ORD-2001", n=3),
    ]


def test_stuck_order_is_flagged_as_sla_delay():
    incidents = detect_all(stuck_events(), now=NOW)
    assert len(incidents) == 1
    inc = incidents[0]
    assert inc.order_id == "ORD-2001"
    assert inc.failure_type == FailureType.SLA_DELAY
    assert inc.category == FailureCategory.ORDER_DELAY
    assert inc.failing_service == Service.PAYMENT  # the stage it never reached


def test_order_that_is_not_late_yet_is_not_flagged():
    just_after = datetime(2026, 12, 1, 10, 1, 3, tzinfo=timezone.utc)  # 60 s after last event
    assert detect_all(stuck_events(), now=just_after) == []


def test_completed_order_is_never_delayed():
    events = [
        make_event(service=s, order="ORD-2002", n=i + 1)
        for i, s in enumerate(["crm", "oms", "inventory", "payment", "provisioning"])
    ]
    assert detect_all(events, now=NOW) == []


def test_failed_order_is_not_also_reported_as_delayed():
    events = [
        make_event(service="crm", order="ORD-2003", n=1),
        make_event(service="provisioning", code=504, latency=30000, order="ORD-2003", n=2),
    ]
    incidents = detect_all(events, now=NOW)
    assert len(incidents) == 1
    assert incidents[0].failure_type == FailureType.GATEWAY_TIMEOUT


def test_sample_data_has_one_stuck_order_ord_1031():
    late = datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc)
    incidents = detect_all(load_sample(), now=late)
    assert len(incidents) == 6
    stuck = next(i for i in incidents if i.order_id == "ORD-1031")
    assert stuck.failure_type == FailureType.SLA_DELAY
    assert stuck.failing_service == Service.PAYMENT

def test_payment_evidence_does_not_claim_payments_are_never_retried():
    # the backend unlocks automatic payment recovery after enough verified human fixes,
    # so the evidence must point at the payment policy and not promise "never"
    reason = classify_event(make_event(service="payment", code=504, latency=30000)).reason
    assert "payment policy" in reason
    assert "never" not in reason and "do not retry" not in reason