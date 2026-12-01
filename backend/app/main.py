from datetime import datetime, timezone
from typing import Dict, List, Optional

from fastapi import FastAPI

from backend.app.errors import ApiError, error_docs, register_error_handlers
from contracts.enums import RecoveryAction, RecoveryResult

from contracts.enums import (
    FailureCategory,
    FailureType,
    IncidentStatus,
    RiskLevel,
    Service,
)
from backend.app.services.lifecycle import ensure_transition
from contracts.models import (
    ApprovalIn,
    DiagnosisIn,
    Incident,
    IncidentCreate,
    OrderEvent,
    RecoveryIn,
)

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


@app.post("/events", status_code=201, responses=error_docs(422))
def ingest_event(event: OrderEvent):
    EVENTS[event.event_id] = event
    return {"stored": event.event_id}


@app.post("/incidents", response_model=Incident, status_code=201, responses=error_docs(422))
def create_incident(payload: IncidentCreate):
    incident = Incident(
        **payload.model_dump(),
        incident_id=next_incident_id(),
        created_at=now(),
        updated_at=now(),
    )
    INCIDENTS[incident.incident_id] = incident
    return incident


@app.get("/incidents", response_model=List[Incident], responses=error_docs(422))
def list_incidents(status: Optional[IncidentStatus] = None):
    items = list(INCIDENTS.values())
    if status:
        items = [i for i in items if i.status == status]
    return items


@app.get("/incidents/{incident_id}", response_model=Incident, responses=error_docs(404))
def get_incident(incident_id: str):
    incident = INCIDENTS.get(incident_id)
    if incident is None:
        raise ApiError(404, "incident_not_found", "incident not found")
    return incident


@app.post("/dev/seed")
def seed():
    """Creates sample incidents so teammates can build without real data."""
    INCIDENTS.clear()
    AUDIT.clear()
    RECOVERY.clear()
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
        incident = Incident(
            incident_id=next_incident_id(),
            created_at=now(),
            updated_at=now(),
            **sample,
        )
        INCIDENTS[incident.incident_id] = incident
    return {"seeded": len(INCIDENTS)}




# ---------------------------------------------------------------
# Workflow: helpers
# ---------------------------------------------------------------
MAX_AUTO_RETRIES = 3
AUDIT: Dict[str, List[dict]] = {}

NEXT_STATUS_BY_RISK = {
    RiskLevel.LOW: IncidentStatus.DIAGNOSED,
    RiskLevel.MEDIUM: IncidentStatus.AWAITING_APPROVAL,
    RiskLevel.HIGH: IncidentStatus.ESCALATED,
}


def find_incident(incident_id: str) -> Incident:
    incident = INCIDENTS.get(incident_id)
    if incident is None:
        raise ApiError(404, "incident_not_found", "incident not found")
    return incident


def audit(incident_id: str, actor: str, action: str, detail: str = "") -> None:
    AUDIT.setdefault(incident_id, []).append(
        {"time": now().isoformat(), "actor": actor, "action": action, "detail": detail}
    )


def update_incident(incident: Incident, **changes) -> Incident:
    updated = incident.model_copy(
        update={**changes, "version": incident.version + 1, "updated_at": now()}
    )
    INCIDENTS[incident.incident_id] = updated
    return updated


# ---------------------------------------------------------------
# Workflow: diagnosis and audit
# ---------------------------------------------------------------
@app.post("/incidents/{incident_id}/diagnosis", response_model=Incident, responses=error_docs(404, 409, 422))
def add_diagnosis(incident_id: str, payload: DiagnosisIn):
    incident = find_incident(incident_id)
    new_status = NEXT_STATUS_BY_RISK[payload.risk_level]
    ensure_transition(incident.status, new_status)
    updated = update_incident(
        incident,
        status=new_status,
        root_cause=payload.root_cause,
        confidence=payload.confidence,
        risk_level=payload.risk_level,
        recommended_action=payload.recommended_action,
        evidence=incident.evidence + payload.evidence,
    )
    audit(
        incident_id,
        "diagnosis_module",
        "diagnosis_added",
        f"risk={payload.risk_level.value}, status -> {new_status.value}",
    )
    return updated


@app.get("/incidents/{incident_id}/audit", responses=error_docs(404))
def get_audit(incident_id: str):
    find_incident(incident_id)
    return AUDIT.get(incident_id, [])



# ---------------------------------------------------------------
# Workflow: recovery and approval
# ---------------------------------------------------------------
RECOVERY: Dict[str, List[dict]] = {}


@app.post("/incidents/{incident_id}/recovery", responses=error_docs(403, 404, 409, 422))
def record_recovery(incident_id: str, payload: RecoveryIn):
    incident = find_incident(incident_id)
    actions = RECOVERY.setdefault(incident_id, [])

    # Rule 1: the same idempotency key never creates a second action.
    if payload.idempotency_key:
        for existing in actions:
            if existing.get("idempotency_key") == payload.idempotency_key:
                return {"duplicate": True, "action": existing, "incident": incident}

    # Rule 2: recovery only on a diagnosed or recovering incident.
    if incident.status not in (IncidentStatus.DIAGNOSED, IncidentStatus.RECOVERING):
        raise ApiError(
            409,
            "recovery_not_allowed",
            f"cannot record recovery while incident is '{incident.status.value}'",
        )

    # Rule 3: automatic actions need low risk; uncertain payments are never retried.
    if payload.automatic:
        if incident.risk_level != RiskLevel.LOW:
            raise ApiError(
                403,
                "auto_recovery_not_allowed",
                "automatic recovery is only allowed for low-risk incidents",
            )
        if incident.failure_type == FailureType.PAYMENT_UNCERTAIN:
            raise ApiError(
                403,
                "auto_recovery_not_allowed",
                "uncertain payments are never retried automatically",
            )

    # Rule 3b: a retry of an uncertain payment must carry an idempotency key.
    if (
        incident.failure_type == FailureType.PAYMENT_UNCERTAIN
        and payload.action_type in (RecoveryAction.RETRY, RecoveryAction.RESUBMIT)
        and not payload.idempotency_key
    ):
        raise ApiError(
            422,
            "idempotency_key_required",
            "retrying an uncertain payment requires an idempotency key",
        )
    # Rule 4: attempts are numbered in order, with no gaps.
    expected = len(actions) + 1
    if payload.attempt_number != expected:
        raise ApiError(
            409,
            "attempt_out_of_sequence",
            f"expected attempt {expected}, got {payload.attempt_number}",
        )

    # Rule 5: automatic retries are capped.
    auto_attempts = sum(1 for a in actions if a["automatic"]) + (1 if payload.automatic else 0)
    if payload.automatic and auto_attempts > MAX_AUTO_RETRIES:
        raise ApiError(409, "retry_limit_exceeded", "automatic retry limit reached")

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

    record = payload.model_dump(mode="json")
    record.update(
        action_id=f"ACT-{incident_id[-4:]}-{payload.attempt_number}",
        incident_id=incident_id,
        recorded_at=now().isoformat(),
    )
    actions.append(record)

    updated = update_incident(incident, status=target)
    audit(
        incident_id,
        "recovery_engine" if payload.automatic else "operator",
        "recovery_recorded",
        f"{payload.action_type.value} attempt {payload.attempt_number}: "
        f"{payload.result.value}, verified={payload.verified}, status -> {target.value}",
    )
    return {"duplicate": False, "action": record, "incident": updated}


@app.get("/incidents/{incident_id}/recovery", responses=error_docs(404))
def list_recovery(incident_id: str):
    find_incident(incident_id)
    return RECOVERY.get(incident_id, [])


@app.post("/incidents/{incident_id}/approval", response_model=Incident, responses=error_docs(404, 409, 422))
def decide_approval(incident_id: str, payload: ApprovalIn):
    incident = find_incident(incident_id)
    if incident.status != IncidentStatus.AWAITING_APPROVAL:
        raise ApiError(
            409,
            "approval_not_pending",
            f"incident is '{incident.status.value}', not awaiting approval",
        )
    approved = payload.decision == "approve"
    target = IncidentStatus.RECOVERING if approved else IncidentStatus.ESCALATED
    ensure_transition(incident.status, target)
    updated = update_incident(incident, status=target)
    audit(
        incident_id,
        payload.operator,
        "operator_approved" if approved else "operator_rejected",
        payload.notes or "",
    )
    return updated


# ---------------------------------------------------------------
# Workflow: recovery and approval
# ---------------------------------------------------------------
RECOVERY: Dict[str, List[dict]] = {}


@app.post("/incidents/{incident_id}/recovery", responses=error_docs(403, 404, 409, 422))
def record_recovery(incident_id: str, payload: RecoveryIn):
    incident = find_incident(incident_id)
    actions = RECOVERY.setdefault(incident_id, [])

    # Rule 1: the same idempotency key never creates a second action.
    if payload.idempotency_key:
        for existing in actions:
            if existing.get("idempotency_key") == payload.idempotency_key:
                return {"duplicate": True, "action": existing, "incident": incident}

    # Rule 2: recovery only on a diagnosed or recovering incident.
    if incident.status not in (IncidentStatus.DIAGNOSED, IncidentStatus.RECOVERING):
        raise ApiError(
            409,
            "recovery_not_allowed",
            f"cannot record recovery while incident is '{incident.status.value}'",
        )

    # Rule 3: automatic actions need low risk; uncertain payments are never retried.
    if payload.automatic:
        if incident.risk_level != RiskLevel.LOW:
            raise ApiError(
                403,
                "auto_recovery_not_allowed",
                "automatic recovery is only allowed for low-risk incidents",
            )
        if incident.failure_type == FailureType.PAYMENT_UNCERTAIN:
            raise ApiError(
                403,
                "auto_recovery_not_allowed",
                "uncertain payments are never retried automatically",
            )

    # Rule 3b: a retry of an uncertain payment must carry an idempotency key.
    if (
        incident.failure_type == FailureType.PAYMENT_UNCERTAIN
        and payload.action_type in (RecoveryAction.RETRY, RecoveryAction.RESUBMIT)
        and not payload.idempotency_key
    ):
        raise ApiError(
            422,
            "idempotency_key_required",
            "retrying an uncertain payment requires an idempotency key",
        )
    # Rule 4: attempts are numbered in order, with no gaps.
    expected = len(actions) + 1
    if payload.attempt_number != expected:
        raise ApiError(
            409,
            "attempt_out_of_sequence",
            f"expected attempt {expected}, got {payload.attempt_number}",
        )

    # Rule 5: automatic retries are capped.
    auto_attempts = sum(1 for a in actions if a["automatic"]) + (1 if payload.automatic else 0)
    if payload.automatic and auto_attempts > MAX_AUTO_RETRIES:
        raise ApiError(409, "retry_limit_exceeded", "automatic retry limit reached")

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

    record = payload.model_dump(mode="json")
    record.update(
        action_id=f"ACT-{incident_id[-4:]}-{payload.attempt_number}",
        incident_id=incident_id,
        recorded_at=now().isoformat(),
    )
    actions.append(record)

    updated = update_incident(incident, status=target)
    audit(
        incident_id,
        "recovery_engine" if payload.automatic else "operator",
        "recovery_recorded",
        f"{payload.action_type.value} attempt {payload.attempt_number}: "
        f"{payload.result.value}, verified={payload.verified}, status -> {target.value}",
    )
    return {"duplicate": False, "action": record, "incident": updated}


@app.get("/incidents/{incident_id}/recovery", responses=error_docs(404))
def list_recovery(incident_id: str):
    find_incident(incident_id)
    return RECOVERY.get(incident_id, [])


@app.post("/incidents/{incident_id}/approval", response_model=Incident, responses=error_docs(404, 409, 422))
def decide_approval(incident_id: str, payload: ApprovalIn):
    incident = find_incident(incident_id)
    if incident.status != IncidentStatus.AWAITING_APPROVAL:
        raise ApiError(
            409,
            "approval_not_pending",
            f"incident is '{incident.status.value}', not awaiting approval",
        )
    approved = payload.decision == "approve"
    target = IncidentStatus.RECOVERING if approved else IncidentStatus.ESCALATED
    ensure_transition(incident.status, target)
    updated = update_incident(incident, status=target)
    audit(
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
):
    items = list(EVENTS.values())
    if order_id:
        items = [e for e in items if e.order_id == order_id]
    if service:
        items = [e for e in items if e.service == service]
    items.sort(key=lambda e: e.timestamp)
    return items[:limit]


@app.get(
    "/orders/{order_id}/timeline",
    response_model=OrderTimeline,
    responses=error_docs(404, 422),
)
def order_timeline(order_id: str = Path(..., pattern=r"^ORD-\d+$")):
    events = sorted(
        (e for e in EVENTS.values() if e.order_id == order_id),
        key=lambda e: e.timestamp,
    )
    incident_ids = [i.incident_id for i in INCIDENTS.values() if i.order_id == order_id]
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
def metrics_summary():
    incidents = list(INCIDENTS.values())
    by_status: Dict[str, int] = {}
    by_type: Dict[str, int] = {}
    for inc in incidents:
        by_status[inc.status.value] = by_status.get(inc.status.value, 0) + 1
        by_type[inc.failure_type.value] = by_type.get(inc.failure_type.value, 0) + 1

    resolved = [i for i in incidents if i.status == IncidentStatus.RESOLVED]
    escalated = [i for i in incidents if i.status == IncidentStatus.ESCALATED]
    auto_resolved = [
        i
        for i in resolved
        if RECOVERY.get(i.incident_id)
        and all(a["automatic"] for a in RECOVERY[i.incident_id])
    ]

    mttr = None
    if resolved:
        total = sum((i.updated_at - i.created_at).total_seconds() for i in resolved)
        mttr = round(total / len(resolved), 2)
    percent = round(100 * len(auto_resolved) / len(incidents), 1) if incidents else None

    return MetricsSummary(
        total_events=len(EVENTS),
        total_incidents=len(incidents),
        incidents_by_status=by_status,
        incidents_by_failure_type=by_type,
        resolved_count=len(resolved),
        escalated_count=len(escalated),
        auto_resolved_count=len(auto_resolved),
        auto_resolved_percent=percent,
        mttr_seconds=mttr,
    )

