"""Uncertain-payment tiers: how many verified human resolutions unlock automation."""
import os
from typing import Optional

from contracts.enums import RiskLevel


def threshold(risk: Optional[RiskLevel]) -> Optional[int]:
    """Human resolutions needed before automation. None means never (high risk)."""
    if risk == RiskLevel.LOW:
        return int(os.getenv("PAYMENT_LOW_THRESHOLD", "1"))
    if risk == RiskLevel.MEDIUM:
        return int(os.getenv("PAYMENT_MEDIUM_THRESHOLD", "3"))
    return None


def automation_unlocked(risk: Optional[RiskLevel], human_count: int) -> bool:
    need = threshold(risk)
    return need is not None and human_count >= need