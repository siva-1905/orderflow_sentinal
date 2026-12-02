import io
import json
import logging
from datetime import datetime, timezone

from contracts.enums import FailureCategory, FailureType, Service
from contracts.models import IncidentCreate, OrderEvent
from detection.logging_setup import JsonFormatter, get_logger, log_event, log_incident
from detection.rules import classify_event


def make_event(service="provisioning", code=200, latency=100, order="ORD-1025", n=1):
    return OrderEvent(
        event_id=f"EVT-{n:04d}",
        order_id=order,
        service=service,
        status_code=code,
        latency_ms=latency,
        timestamp=datetime(2026, 12, 1, 10, 0, n, tzinfo=timezone.utc),
    )


def make_logger(name):
    """A logger that writes to memory, so tests never touch the real log file."""
    stream = io.StringIO()
    logger = get_logger(name=name, handler=logging.StreamHandler(stream))
    return logger, stream


def records(stream):
    return [json.loads(line) for line in stream.getvalue().splitlines()]


def test_every_event_record_is_one_json_line_with_order_id():
    logger, stream = make_logger("test.order_id")
    log_event(logger, make_event(order="ORD-1025", n=1))
    log_event(logger, make_event(order="ORD-1026", n=2))
    lines = records(stream)
    assert len(lines) == 2
    assert [r["order_id"] for r in lines] == ["ORD-1025", "ORD-1026"]
    assert all(r["kind"] == "order_event" for r in lines)


def test_healthy_event_is_logged_as_info():
    logger, stream = make_logger("test.healthy")
    event = make_event(code=200)
    log_event(logger, event, classify_event(event))
    record = records(stream)[0]
    assert record["level"] == "INFO"
    assert "failure_type" not in record


def test_failing_event_is_logged_as_warning_with_failure_type():
    logger, stream = make_logger("test.failing")
    event = make_event(code=504, latency=30000)
    log_event(logger, event, classify_event(event))
    record = records(stream)[0]
    assert record["level"] == "WARNING"
    assert record["failure_type"] == "gateway_timeout"
    assert record["status_code"] == 504
    assert record["service"] == "provisioning"


def test_event_record_has_the_fields_a_teammate_needs():
    logger, stream = make_logger("test.fields")
    log_event(logger, make_event())
    record = records(stream)[0]
    for key in ("time", "level", "message", "order_id", "event_id", "service",
                "status_code", "latency_ms", "retry_count", "event_time"):
        assert key in record


def test_incident_record_has_order_id_and_evidence():
    logger, stream = make_logger("test.incident")
    incident = IncidentCreate(
        order_id="ORD-1025",
        category=FailureCategory.API_ERROR,
        failure_type=FailureType.GATEWAY_TIMEOUT,
        failing_service=Service.PROVISIONING,
        evidence=["HTTP 504 gateway timeout"],
    )
    log_incident(logger, incident)
    record = records(stream)[0]
    assert record["kind"] == "incident_detected"
    assert record["order_id"] == "ORD-1025"
    assert record["failure_type"] == "gateway_timeout"
    assert record["evidence"] == ["HTTP 504 gateway timeout"]


def test_json_formatter_never_breaks_a_line():
    formatter = JsonFormatter()
    record = logging.LogRecord("x", logging.INFO, "f.py", 1, "line one\nline two", None, None)
    assert "\n" not in formatter.format(record)