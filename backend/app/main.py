from datetime import datetime, timezone
from typing import Dict, List, Optional
from fastapi import Depends, FastAPI, Path, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from backend.app.errors import ApiError, error_docs, register_error_handlers
from contracts.enums import RecoveryAction, RecoveryResult

from backend.app.db import repository
from backend.app.db.database import get_db, init_db

from contracts.enums import (
    FailureCategory,
    FailureType,
    IncidentStatus,
    RiskLevel,
    Service,
)
from backend.app.services.lifecycle import ensure_transition
from backend.app.services.payment_policy import automation_unlocked
from backend.app.services.recovery_rules import check_recovery_allowed, find_duplicate
from contracts.models import (
    ApprovalIn,
    DiagnosisIn,
    Incident,
    IncidentCreate,
    OrderEvent,
    RecoveryIn,
    RecoveryCheckIn,
)
from simulator.api import router as scenario_router
app = FastAPI(title="OrderFlow Sentinel API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
register_error_handlers(app)
app.include_router(scenario_router)
init_db()

def now() -> datetime:
    return datetime.now(timezone.utc)


@app.get("/")
def root():
    return {"service": "OrderFlow Sentinel API", "docs": "/docs", "health": "/health"}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/events", status_code=201, responses=error_docs(422))
def ingest_event(event: OrderEvent, db: Session = Depends(get_db)):
    repository.add_event(db, event)
    return {"stored": event.event_id}


@app.post("/incidents", response_model=Incident, status_code=201, responses=error_docs(422))
def create_incident(payload: IncidentCreate, db: Session = Depends(get_db)):
    row = repository.create_incident(db, now(), **payload.model_dump())
    return repository.incident_from_row(row)


@app.get("/incidents", response_model=List[Incident], responses=error_docs(422))
def list_incidents(status: Optional[IncidentStatus] = None, db: Session = Depends(get_db)):
    rows = repository.list_incidents(db, status=status)
    return [repository.incident_from_row(r) for r in rows]


@app.get("/incidents/{incident_id}", response_model=Incident, responses=error_docs(404))
def get_incident(incident_id: str, db: Session = Depends(get_db)):
    return find_incident(db, incident_id)


@app.post("/dev/seed")
def seed(db: Session = Depends(get_db)):
    """Creates sample incidents so teammates can build without real data."""
    repository.clear_incident_data(db)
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
            status=IncidentStatus.ESCALATED,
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
            status=IncidentStatus.AWAITING_APPROVAL,
            root_cause="Address format invalid",
            confidence=0.8,
            risk_level=RiskLevel.MEDIUM,
            recommended_action="Normalise address and resubmit after approval",
        ),
    ]
    for sample in samples:
        repository.create_incident(db, now(), **sample)
    return {"seeded": len(samples)}


# ---------------------------------------------------------------
# Workflow: helpers
# ---------------------------------------------------------------
def has_resolution_for(db: Session, incident: Incident) -> bool:
    return repository.get_resolution(db, incident.failure_type, incident.failing_service) is not None


def payment_flags(db: Session, incident: Incident) -> dict:
    """Tier facts for an uncertain payment. Empty for every other failure type."""
    if incident.failure_type != FailureType.PAYMENT_UNCERTAIN:
        return {}
    human = repository.count_human_payment_resolutions(db, incident.risk_level)
    return {
        "payment_unlocked": automation_unlocked(incident.risk_level, human),
        "payment_already_recovered": repository.order_has_verified_payment_recovery(
            db, incident.order_id, incident.incident_id
        ),
    }

def learn_resolution(db: Session, incident: Incident, action_type, notes, automatic: bool) -> None:
    """Remember what a human did to fix a high-risk failure, so the next one can be automatic."""
    if automatic:
        return
    if incident.failure_type == FailureType.PAYMENT_UNCERTAIN:
        audit(
            db,
            incident.incident_id,
            "recovery_engine",
            "payment_resolution_recorded",
            f"verified human fix on a {incident.risk_level.value if incident.risk_level else 'unknown'}-risk uncertain payment counts toward its tier",
        )
        return
    if incident.risk_level != RiskLevel.HIGH:
        return
    saved = repository.save_resolution(
        db,
        now(),
        failure_type=incident.failure_type,
        failing_service=incident.failing_service,
        action_type=action_type,
        notes=notes,
        source_incident_id=incident.incident_id,
    )
    if saved:
        audit(
            db,
            incident.incident_id,
            "recovery_engine",
            "resolution_learned",
            f"saved the human fix as a recorded resolution for {incident.failure_type.value}",
        )
        
MAX_AUTO_RETRIES = 3

NEXT_STATUS_BY_RISK = {
    RiskLevel.LOW: IncidentStatus.DIAGNOSED,
    RiskLevel.MEDIUM: IncidentStatus.DIAGNOSED,
    RiskLevel.HIGH: IncidentStatus.AWAITING_APPROVAL,
}


def find_incident(db: Session, incident_id: str) -> Incident:
    row = repository.get_incident(db, incident_id)
    if row is None:
        raise ApiError(404, "incident_not_found", "incident not found")
    return repository.incident_from_row(row)


def audit(db: Session, incident_id: str, actor: str, action: str, detail: str = "") -> None:
    repository.append_audit(db, incident_id, now(), actor, action, detail)


def update_incident(db: Session, incident: Incident, **changes) -> Incident:
    row = repository.get_incident(db, incident.incident_id)
    return repository.incident_from_row(repository.update_incident(db, row, now(), **changes))


# ---------------------------------------------------------------
# Workflow: diagnosis and audit
# ---------------------------------------------------------------
@app.post("/incidents/{incident_id}/diagnosis", response_model=Incident, responses=error_docs(404, 409, 422))
def add_diagnosis(incident_id: str, payload: DiagnosisIn, db: Session = Depends(get_db)):
    incident = find_incident(db, incident_id)
    new_status = NEXT_STATUS_BY_RISK[payload.risk_level]
    if incident.failure_type == FailureType.PAYMENT_UNCERTAIN:
        human = repository.count_human_payment_resolutions(db, payload.risk_level)
        unlocked = automation_unlocked(payload.risk_level, human)
        new_status = IncidentStatus.DIAGNOSED if unlocked else IncidentStatus.AWAITING_APPROVAL
    matched = None
    if payload.risk_level == RiskLevel.HIGH and incident.failure_type != FailureType.PAYMENT_UNCERTAIN:
        matched = repository.get_resolution(db, incident.failure_type, incident.failing_service)
        if matched is not None:
            new_status = IncidentStatus.DIAGNOSED
    ensure_transition(incident.status, new_status)
    if matched is not None:
        repository.mark_resolution_used(db, incident.failure_type, incident.failing_service)
    updated = update_incident(
        db,
        incident,
        status=new_status,
        root_cause=payload.root_cause,
        confidence=payload.confidence,
        risk_level=payload.risk_level,
        recommended_action=payload.recommended_action,
        evidence=incident.evidence + payload.evidence,
    )
    audit(
        db,
        incident_id,
        "diagnosis_module",
        "diagnosis_added",
        f"risk={payload.risk_level.value}, status -> {new_status.value}"
        + (f"; recorded resolution {matched['source_incident_id']} ({matched['action_type']})" if matched else ""),
    )
    return updated


@app.get("/incidents/{incident_id}/audit", responses=error_docs(404))
def get_audit(incident_id: str, db: Session = Depends(get_db)):
    find_incident(db, incident_id)
    return repository.list_audit(db, incident_id)

# ---------------------------------------------------------------
# Workflow: recovery and approval
# ---------------------------------------------------------------

@app.post("/incidents/{incident_id}/recovery", responses=error_docs(403, 404, 409, 422))
def record_recovery(incident_id: str, payload: RecoveryIn, db: Session = Depends(get_db)):
    incident = find_incident(db,incident_id)
    actions = repository.list_recovery_actions(db, incident_id)

    # Rule 1: the same idempotency key never creates a second action.
    existing = find_duplicate(actions, payload.idempotency_key)
    if existing is not None:
        return {"duplicate": True, "action": existing, "incident": incident}

    # Rules 2-5 live in one shared function, also used by /recovery/check.
    auto_attempts = check_recovery_allowed(
        incident,
        actions,
        action_type=payload.action_type,
        automatic=payload.automatic,
        attempt_number=payload.attempt_number,
        idempotency_key=payload.idempotency_key,
        max_auto_retries=MAX_AUTO_RETRIES,
        has_resolution=has_resolution_for(db, incident),
        **payment_flags(db, incident),
    )
    # Decide the next status.
    current = incident.status
    if current == IncidentStatus.DIAGNOSED:
        ensure_transition(current, IncidentStatus.RECOVERING)
        current = IncidentStatus.RECOVERING

    if payload.action_type == RecoveryAction.ESCALATE:
        target = IncidentStatus.ESCALATED
    elif payload.result == RecoveryResult.SUCCESS and payload.verified:
        target = IncidentStatus.RESOLVED  # Rule 6: only after verification
    elif (
        payload.result == RecoveryResult.FAILED
        and payload.automatic
        and auto_attempts >= MAX_AUTO_RETRIES
    ):
        target = IncidentStatus.ESCALATED
    else:
        target = IncidentStatus.RECOVERING

    if target != current:
        ensure_transition(current, target)

    record = repository.add_recovery_action(db, incident_id, now(), **payload.model_dump())

    updated = update_incident(db, incident, status=target)
    audit(
        db,
        incident_id,
        "recovery_engine" if payload.automatic else "operator",
        "recovery_recorded",
        f"{payload.action_type.value} attempt {payload.attempt_number}: "
        f"{payload.result.value}, verified={payload.verified}, status -> {target.value}",
    )
    if target == IncidentStatus.RESOLVED:
        learn_resolution(db, incident, payload.action_type, payload.notes, payload.automatic)
    return {"duplicate": False, "action": record, "incident": updated}


@app.get("/incidents/{incident_id}/recovery", responses=error_docs(404))
def list_recovery(incident_id: str, db: Session = Depends(get_db)):
    find_incident(db, incident_id)
    return repository.list_recovery_actions(db, incident_id)

@app.get("/resolutions")
def list_resolutions(db: Session = Depends(get_db)):
    return repository.list_resolutions(db)


@app.get("/incidents/{incident_id}/resolution", responses=error_docs(404))
def incident_resolution(incident_id: str, db: Session = Depends(get_db)):
    """The recorded human fix that applies to this incident, or null if none."""
    incident = find_incident(db, incident_id)
    return repository.get_resolution(db, incident.failure_type, incident.failing_service)

@app.post("/incidents/{incident_id}/recovery/check", responses=error_docs(403, 404, 409, 422))
def check_recovery(incident_id: str, payload: RecoveryCheckIn, db: Session = Depends(get_db)):
    """Pre-flight: runs the same rules as recording, but writes nothing."""
    incident = find_incident(db, incident_id)
    actions = repository.list_recovery_actions(db, incident_id) # read only

    existing = find_duplicate(actions, payload.idempotency_key)
    if existing is not None:
        return {
            "allowed": False,
            "duplicate": True,
            "action": existing,
            "next_attempt_number": len(actions) + 1,
        }

    check_recovery_allowed(
        incident,
        actions,
        action_type=payload.action_type,
        automatic=payload.automatic,
        attempt_number=payload.attempt_number,
        idempotency_key=payload.idempotency_key,
        max_auto_retries=MAX_AUTO_RETRIES,
        has_resolution=has_resolution_for(db, incident),
        **payment_flags(db, incident),
    )
    return {"allowed": True, "duplicate": False, "next_attempt_number": len(actions) + 1}

@app.post(
    "/incidents/{incident_id}/recovery/{attempt_number}/verify",
    responses=error_docs(404, 409),
)
def verify_recovery(incident_id: str, attempt_number: int, db: Session = Depends(get_db)):
    incident = find_incident(db, incident_id)
    actions = repository.list_recovery_actions(db, incident_id)
    action = next((a for a in actions if a["attempt_number"] == attempt_number), None)

    # Check everything first; change nothing until all checks pass.
    if action is None:
        raise ApiError(404, "recovery_attempt_not_found", "recovery attempt not found")
    if action["result"] != RecoveryResult.SUCCESS.value:
        raise ApiError(409, "attempt_not_successful", "only a successful attempt can be verified")
    if action["verified"]:
        raise ApiError(409, "already_verified", "this attempt is already verified")
    if incident.status != IncidentStatus.RECOVERING:
        raise ApiError(409, "incident_not_recovering", "incident is not in the recovering state")
    ensure_transition(incident.status, IncidentStatus.RESOLVED)

    verified = repository.mark_recovery_verified(db, incident_id, attempt_number)
    updated = update_incident(db, incident, status=IncidentStatus.RESOLVED)
    audit(
        db,
        incident_id,
        "operator",
        "recovery_verified",
        f"attempt {attempt_number} verified, status -> resolved",
    )
    learn_resolution(db, incident, action["action_type"], action["notes"], action["automatic"])
    return {"action": verified, "incident": updated}

@app.post("/incidents/{incident_id}/approval", response_model=Incident, responses=error_docs(404, 409, 422))
def decide_approval(incident_id: str, payload: ApprovalIn, db: Session = Depends(get_db)):
    incident = find_incident(db, incident_id)
    if incident.status != IncidentStatus.AWAITING_APPROVAL:
        raise ApiError(
            409,
            "approval_not_pending",
            f"incident is '{incident.status.value}', not awaiting approval",
        )
    approved = payload.decision == "approve"
    target = IncidentStatus.RECOVERING if approved else IncidentStatus.ESCALATED
    ensure_transition(incident.status, target)
    updated = update_incident(db, incident, status=target)
    audit(
        db,
        incident_id,
        payload.operator,
        "operator_approved" if approved else "operator_rejected",
        payload.notes or "",
    )
    return updated


# ---------------------------------------------------------------
# Read endpoints for teammates: events, order timeline, metrics
# ---------------------------------------------------------------
from fastapi import Path, Query

from contracts.models import MetricsSummary, OrderTimeline

EXPECTED_SERVICE_ORDER = [
    Service.CRM,
    Service.OMS,
    Service.INVENTORY,
    Service.PAYMENT,
    Service.PROVISIONING,
]


@app.get("/events", response_model=List[OrderEvent], responses=error_docs(422))
def list_events(
    order_id: Optional[str] = Query(None, pattern=r"^ORD-\d+$"),
    service: Optional[Service] = None,
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    rows = repository.list_events(db, order_id=order_id, service=service, limit=limit)
    return [repository.event_from_row(r) for r in rows]

@app.get(
    "/orders/{order_id}/timeline",
    response_model=OrderTimeline,
    responses=error_docs(404, 422),
)
def order_timeline(order_id: str = Path(..., pattern=r"^ORD-\d+$"), db: Session = Depends(get_db)):
    events = [
        repository.event_from_row(r)
        for r in repository.list_events(db, order_id=order_id)
    ]
    incident_ids = [r.incident_id for r in repository.list_incidents(db, order_id=order_id)]
    if not events and not incident_ids:
        raise ApiError(404, "order_not_found", "no events or incidents for this order")
    seen = {e.service for e in events}
    return OrderTimeline(
        order_id=order_id,
        event_count=len(events),
        events=events,
        incident_ids=incident_ids,
        services_seen=[s for s in EXPECTED_SERVICE_ORDER if s in seen],
        missing_services=[s for s in EXPECTED_SERVICE_ORDER if s not in seen],
    )


@app.get("/metrics/summary", response_model=MetricsSummary)
def metrics_summary(db: Session = Depends(get_db)):
    incidents = [repository.incident_from_row(r) for r in repository.list_incidents(db)]
    by_status: Dict[str, int] = {}
    by_type: Dict[str, int] = {}
    for inc in incidents:
        by_status[inc.status.value] = by_status.get(inc.status.value, 0) + 1
        by_type[inc.failure_type.value] = by_type.get(inc.failure_type.value, 0) + 1

    resolved = [i for i in incidents if i.status == IncidentStatus.RESOLVED]
    escalated = [i for i in incidents if i.status == IncidentStatus.ESCALATED]
    auto_resolved = []
    for i in resolved:
        acts = repository.list_recovery_actions(db, i.incident_id)
        if acts and all(a["automatic"] for a in acts):
            auto_resolved.append(i)

    mttr = None
    if resolved:
        total = sum((i.updated_at - i.created_at).total_seconds() for i in resolved)
        mttr = round(total / len(resolved), 2)
    percent = round(100 * len(auto_resolved) / len(incidents), 1) if incidents else None

    return MetricsSummary(
        total_events=repository.count_events(db),
        total_incidents=len(incidents),
        incidents_by_status=by_status,
        incidents_by_failure_type=by_type,
        resolved_count=len(resolved),
        escalated_count=len(escalated),
        auto_resolved_count=len(auto_resolved),
        auto_resolved_percent=percent,
        mttr_seconds=mttr,
    )



