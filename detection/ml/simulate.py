"""Simulated events for testing the shadow baseline. ALL DATA HERE IS INVENTED.

Healthy latency per service is log-normal around a typical value. Faults are
injected at a chosen rate:
  hard      status 503, 504 or 422 (the rules should catch these)
  degraded  status 200 but much slower than usual, sometimes still under the
            rules' fixed limits (only the baseline can notice those)
"""
import math
import random
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Tuple

from contracts.enums import Service
from contracts.models import OrderEvent

TYPICAL_MS = {
    Service.CRM: 120,
    Service.OMS: 180,
    Service.INVENTORY: 150,
    Service.PAYMENT: 900,
    Service.PROVISIONING: 350,
}
SPREAD = 0.25  # log-normal sigma for healthy latency


def make_events(
    n_orders: int, fault_rate: float, seed: int
) -> Tuple[List[OrderEvent], Dict[str, str]]:
    """Return (events, labels). labels maps event_id to "hard", "degraded" or "healthy"."""
    rng = random.Random(seed)
    start = datetime(2026, 12, 1, 8, 0, 0, tzinfo=timezone.utc)
    events: List[OrderEvent] = []
    labels: Dict[str, str] = {}
    n = 0
    for order in range(n_orders):
        order_id = f"ORD-{2000 + order}"
        for service, typical in TYPICAL_MS.items():
            n += 1
            latency = typical * math.exp(rng.gauss(0, SPREAD))
            code, label = 200, "healthy"
            if rng.random() < fault_rate:
                if rng.random() < 0.5:
                    label, code = "hard", rng.choice([503, 504, 422])
                else:
                    label = "degraded"
                    latency = typical * rng.uniform(1.8, 10.0)
            event_id = f"EVT-{n:06d}"
            labels[event_id] = label
            events.append(
                OrderEvent(
                    event_id=event_id,
                    order_id=order_id,
                    service=service,
                    status_code=code,
                    latency_ms=int(latency),
                    timestamp=start + timedelta(seconds=n),
                )
            )
    return events, labels