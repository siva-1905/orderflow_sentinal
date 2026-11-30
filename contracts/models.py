from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from contracts.enums import Service


class OrderEvent(BaseModel):
    event_id: str = Field(..., min_length=1, examples=["EVT-0001"])
    order_id: str = Field(..., pattern=r"^ORD-\d+$", examples=["ORD-1025"])
    service: Service
    status_code: Optional[int] = Field(None, ge=100, le=599)
    latency_ms: int = Field(..., ge=0)
    retry_count: int = Field(0, ge=0)
    idempotency_key: Optional[str] = None
    error_message: Optional[str] = None
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def timestamp_must_have_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("timestamp must include a timezone, use UTC")
        return value