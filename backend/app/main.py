from datetime import datetime, timezone
from typing import Dict, List, Optional

from fastapi import FastAPI

from backend.app.errors import ApiError, register_error_handlers

from contracts.enums import (
    FailureCategory,
    FailureType,
    IncidentStatus,
    RiskLevel,
    Service,
)
from contracts.models import Incident, IncidentCreate, OrderEvent

app = FastAPI(title="OrderFlow Sentinel API", version="0.1.0")
register_error_handlers(app)

# In-memory storage for the stub. Phase 2 replaces this with SQLite.
EVENTS: Dict[str, OrderEvent] = {}
INCIDENTS: Dict[str, Incident] = {}


def now() -> datetime:
    return datetime.now(timezone.utc)


def next_incident_id() -> str:
    return f"INC-{len(INCIDENTS) + 1:04d}"

@app.get("/")
def root():
    return {"service": "OrderFlow Sentinel API", "docs": "/docs", "health": "/health"}

@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/events", status_code=201)
def ingest_event(event: OrderEvent):
    EVENTS[event.event_id] = event
    return {"stored": event.event_id}


@app.post("/incidents", response_model=Incident, status_code=201)
def create_incident(payload: IncidentCreate):
    incident = Incident(
        **payload.model_dump(),
        incident_id=next_incident_id(),
        created_at=now(),
        updated_at=now(),
    )
    INCIDENTS[incident.incident_id] = incident
    return incident


@app.get("/incidents", response_model=List[Incident])
def list_incidents(status: Optional[IncidentStatus] = None):
    items = list(INCIDENTS.values())
    if status:
        items = [i for i in items if i.status == status]
    return items


@app.get("/incidents/{incident_id}", response_model=Incident)
def get_incident(incident_id: str):
    incident = INCIDENTS.get(incident_id)
    if incident is None:
        raise ApiError(404, "incident_not_found", "incident not found")
    return incident


@app.post("/dev/seed")
def seed():
    """Creates sample incidents so teammates can build without real data."""
    INCIDENTS.clear()
    samples = [
        dict(
            order_id="ORD-1025",
            category=FailureCategory.API_ERROR,
            failure_type=FailureType.GATEWAY_TIMEOUT,
            failing_service=Service.PROVISIONING,
            evidence=["HTTP 504 from provisioning gateway", "CRM, OMS, inventory and payment succeeded"],
            status=IncidentStatus.DETECTED,
        ),
        dict(
            order_id="ORD-1026",
            category=FailureCategory.API_ERROR,
            failure_type=FailureType.PAYMENT_UNCERTAIN,
            failing_service=Service.PAYMENT,
            evidence=["Payment API timed out; charge outcome unknown"],
            status=IncidentStatus.AWAITING_APPROVAL,
            root_cause="Payment outcome unknown after timeout",
            confidence=0.9,
            risk_level=RiskLevel.HIGH,
            recommended_action="Escalate for reconciliation",
        ),
        dict(
            order_id="ORD-1027",
            category=FailureCategory.ORDER_REJECTION,
            failure_type=FailureType.VALIDATION_REJECT,
            failing_service=Service.OMS,
            evidence=["Address failed validation"],
            status=IncidentStatus.DIAGNOSED,
            root_cause="Address format invalid",
            confidence=0.8,
            risk_level=RiskLevel.MEDIUM,
            recommended_action="Normalise address and resubmit after approval",
        ),
    ]
    for sample in samples:
        incident = Incident(
            incident_id=next_incident_id(),
            created_at=now(),
            updated_at=now(),
            **sample,
        )
        INCIDENTS[incident.incident_id] = incident
    return {"seeded": len(INCIDENTS)}

