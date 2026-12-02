"""Structured JSON logging for the detection module.

Every record is ONE line of JSON and always carries the order_id, so one
order can be followed from its first event to its incident.

Records are written to logs/detection.log in the project root.
Do not name this file logging.py: it would hide Python's own logging module.
"""
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from contracts.models import IncidentCreate, OrderEvent
from detection.rules import Classification

LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
LOG_FILE = LOG_DIR / "detection.log"
LOGGER_NAME = "orderflow.detection"


class JsonFormatter(logging.Formatter):
    """Turns a log record into one line of JSON."""

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "message": record.getMessage(),
        }
        entry.update(getattr(record, "fields", {}))
        return json.dumps(entry, default=str)


def get_logger(
    name: str = LOGGER_NAME, handler: Optional[logging.Handler] = None
) -> logging.Logger:
    """Return a logger that writes JSON. By default it writes to LOG_FILE."""
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger  # already set up, do not add a second handler
    if handler is None:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger


def log_event(
    logger: logging.Logger, event: OrderEvent, classification: Optional[Classification] = None
) -> None:
    """Log one order event. A failing event is a WARNING, a healthy one is INFO."""
    fields = {
        "kind": "order_event",
        "order_id": event.order_id,
        "event_id": event.event_id,
        "service": event.service.value,
        "status_code": event.status_code,
        "latency_ms": event.latency_ms,
        "retry_count": event.retry_count,
        "event_time": event.timestamp.isoformat(),
        "error_message": event.error_message,
    }
    if classification is None:
        logger.info("order event received", extra={"fields": fields})
    else:
        fields["failure_type"] = classification.failure_type.value
        fields["reason"] = classification.reason
        logger.warning("failure detected in order event", extra={"fields": fields})


def log_incident(logger: logging.Logger, incident: IncidentCreate) -> None:
    """Log one incident created by the detector."""
    fields = {
        "kind": "incident_detected",
        "order_id": incident.order_id,
        "category": incident.category.value,
        "failure_type": incident.failure_type.value,
        "failing_service": incident.failing_service.value,
        "evidence": incident.evidence,
    }
    logger.warning("incident detected", extra={"fields": fields})