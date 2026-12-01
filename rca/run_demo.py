
"""Run a demonstration of the OrderFlow Sentinel RCA engine."""

from datetime import datetime, timezone

from contracts.enums import (
    FailureCategory,
    FailureType,
    Service,
)
from contracts.models import Incident, OrderEvent
from rca.engine import diagnose


def create_incident(
    order_id: str,
    failure_type: FailureType,
    category: FailureCategory,
    failing_service: Service,
    evidence: list[str],
) -> Incident:
    """Create a synthetic incident for the RCA demonstration."""
    now = datetime.now(timezone.utc)

    return Incident(
        incident_id=f"INC-{order_id.split('-')[1]}",
        order_id=order_id,
        category=category,
        failure_type=failure_type,
        failing_service=failing_service,
        evidence=evidence,
        created_at=now,
        updated_at=now,
    )


def create_event(
    event_id: str,
    order_id: str,
    service: Service,
    status_code: int | None,
    latency_ms: int,
    error_message: str | None = None,
    idempotency_key: str | None = None,
) -> OrderEvent:
    """Create a synthetic order event."""
    return OrderEvent(
        event_id=event_id,
        order_id=order_id,
        service=service,
        status_code=status_code,
        latency_ms=latency_ms,
        error_message=error_message,
        idempotency_key=idempotency_key,
        timestamp=datetime.now(timezone.utc),
    )


def run_scenario(
    title: str,
    incident: Incident,
    events: list[OrderEvent],
) -> None:
    """Run RCA and display the diagnosis for one scenario."""
    print("\n" + "=" * 65)
    print(f"SCENARIO: {title}")
    print("=" * 65)

    print(f"Order ID       : {incident.order_id}")
    print(f"Failure Type   : {incident.failure_type.value}")
    print(f"Failing Service: {incident.failing_service.value}")

    result = diagnose(incident, events)

    print("\n--- RCA DIAGNOSIS ---")
    print(f"Root Cause          : {result.root_cause}")
    print(f"Confidence          : {result.confidence:.2%}")
    print(f"Risk Level          : {result.risk_level.value}")
    print(f"Recommended Action  : {result.recommended_action}")

    print("\n--- EVIDENCE ---")
    for index, item in enumerate(result.evidence, start=1):
        print(f"{index}. {item}")

    print("=" * 65)


def main() -> None:
    """Run all synthetic RCA demonstration scenarios."""

    # Scenario 1: Provisioning gateway timeout
    incident_1 = create_incident(
        order_id="ORD-1025",
        failure_type=FailureType.GATEWAY_TIMEOUT,
        category=FailureCategory.API_ERROR,
        failing_service=Service.PROVISIONING,
        evidence=["Provisioning gateway returned HTTP 504"],
    )

    events_1 = [
        create_event("EVT-001", "ORD-1025", Service.CRM, 200, 500),
        create_event("EVT-002", "ORD-1025", Service.OMS, 200, 700),
        create_event("EVT-003", "ORD-1025", Service.INVENTORY, 200, 800),
        create_event("EVT-004", "ORD-1025", Service.PAYMENT, 200, 600),
        create_event(
            "EVT-005",
            "ORD-1025",
            Service.PROVISIONING,
            504,
            30000,
            error_message="Provisioning gateway timeout",
            idempotency_key="IDEMP-1025",
        ),
    ]

    run_scenario(
        "Provisioning Gateway Timeout",
        incident_1,
        events_1,
    )

    # Scenario 2: Payment uncertainty
    incident_2 = create_incident(
        order_id="ORD-1026",
        failure_type=FailureType.PAYMENT_UNCERTAIN,
        category=FailureCategory.API_ERROR,
        failing_service=Service.PAYMENT,
        evidence=["Payment gateway timed out; transaction status unknown"],
    )

    events_2 = [
        create_event("EVT-006", "ORD-1026", Service.CRM, 200, 400),
        create_event("EVT-007", "ORD-1026", Service.OMS, 200, 600),
        create_event(
            "EVT-008",
            "ORD-1026",
            Service.PAYMENT,
            504,
            30000,
            error_message="Payment gateway timeout; status unknown",
        ),
    ]

    run_scenario(
        "Payment Transaction Uncertainty",
        incident_2,
        events_2,
    )

    # Scenario 3: Order validation rejection
    incident_3 = create_incident(
        order_id="ORD-1027",
        failure_type=FailureType.VALIDATION_REJECT,
        category=FailureCategory.ORDER_REJECTION,
        failing_service=Service.OMS,
        evidence=["Order rejected because the address format is invalid"],
    )

    events_3 = [
        create_event("EVT-009", "ORD-1027", Service.CRM, 200, 450),
        create_event(
            "EVT-010",
            "ORD-1027",
            Service.OMS,
            422,
            300,
            error_message="Invalid address format",
        ),
    ]

    run_scenario(
        "Order Validation Rejection",
        incident_3,
        events_3,
    )


if __name__ == "__main__":
    main()
