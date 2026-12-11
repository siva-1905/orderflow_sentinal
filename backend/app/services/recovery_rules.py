"""Safety rules for recovery actions.

Used by both POST /incidents/{id}/recovery and POST /incidents/{id}/recovery/check,
so the two endpoints can never disagree. Nothing in this file writes any data.
"""

from typing import Any, Dict, List, Optional

from backend.app.errors import ApiError
from contracts.enums import FailureType, IncidentStatus, RecoveryAction, RiskLevel
from contracts.models import Incident


def find_duplicate(
    actions: List[Dict[str, Any]], idempotency_key: Optional[str]
) -> Optional[Dict[str, Any]]:
    """Rule 1: return the action already stored under this key, if there is one."""
    if not idempotency_key:
        return None
    for existing in actions:
        if existing.get("idempotency_key") == idempotency_key:
            return existing
    return None


def check_recovery_allowed(
    incident: Incident,
    actions: List[Dict[str, Any]],
    *,
    action_type: RecoveryAction,
    automatic: bool,
    attempt_number: int,
    idempotency_key: Optional[str],
    max_auto_retries: int,
    has_resolution: bool = False,
    payment_unlocked: bool = False,
    payment_already_recovered: bool = False,
) -> int:
    """Rules 2-5. Raises ApiError if refused.

    Returns the number of automatic attempts including this one.
    """
    # Rule 2: recovery only on a diagnosed or recovering incident.
    if incident.status not in (IncidentStatus.DIAGNOSED, IncidentStatus.RECOVERING):
        raise ApiError(
            409,
            "recovery_not_allowed",
            f"cannot record recovery while incident is '{incident.status.value}'",
        )

    # Rule 2b: an order's uncertain payment is never recovered twice.
    if incident.failure_type == FailureType.PAYMENT_UNCERTAIN and payment_already_recovered:
        raise ApiError(
            409,
            "payment_already_recovered",
            "this order already has a verified payment recovery",
        )
    # Rule 3: automatic actions need low risk; uncertain payments are never retried.
    if automatic:
        if incident.risk_level == RiskLevel.HIGH and not has_resolution:
            raise ApiError(
                403,
                "auto_recovery_not_allowed",
                "automatic recovery is only allowed for low-risk incidents",
            )
        if incident.failure_type == FailureType.PAYMENT_UNCERTAIN and (
            incident.risk_level == RiskLevel.HIGH or not payment_unlocked
        ):
            raise ApiError(
                403,
                "auto_recovery_not_allowed",
                "uncertain payments are automatic only after enough verified human resolutions at this risk level",
            )

    # Rule 3b: a retry of an uncertain payment must carry an idempotency key.
    if (
        incident.failure_type == FailureType.PAYMENT_UNCERTAIN
        and action_type in (RecoveryAction.RETRY, RecoveryAction.RESUBMIT)
        and not idempotency_key
    ):
        raise ApiError(
            422,
            "idempotency_key_required",
            "retrying an uncertain payment requires an idempotency key",
        )

    # Rule 4: attempts are numbered in order, with no gaps.
    expected = len(actions) + 1
    if attempt_number != expected:
        raise ApiError(
            409,
            "attempt_out_of_sequence",
            f"expected attempt {expected}, got {attempt_number}",
        )

    # Rule 5: automatic retries are capped.
    auto_attempts = sum(1 for a in actions if a["automatic"]) + (1 if automatic else 0)
    if automatic and auto_attempts > max_auto_retries:
        raise ApiError(409, "retry_limit_exceeded", "automatic retry limit reached")

    return auto_attempts

