"""Shadow baseline: how unusual is an event's latency for ITS OWN service?

This is a robust statistical baseline, not scikit-learn. It uses only the Python
standard library, so it runs even where Windows blocks compiled packages. It is
the first step toward a real model such as Isolation Forest.

How it works
- fit(): for every service, learn the typical latency (median) and the usual
  spread (median absolute deviation) on the log scale.
- score(): z = how many "usual spreads" above typical this latency is.
- is_anomaly(): True when z >= z_threshold (only unusually SLOW counts).

Why it adds value over the rules: the rules use fixed limits (for example 5000 ms).
A service that normally answers in 350 ms but now takes 2800 ms passes every fixed
limit, yet it is 8 times slower than usual. The baseline can warn about that early.
"""
import math
from statistics import median
from typing import Dict, Iterable, Optional, Tuple

from contracts.enums import Service
from contracts.models import OrderEvent

Z_THRESHOLD = 3.5   # about 2.4 times slower than usual when spread is 0.25
MIN_EVENTS = 20     # need at least this many events per service to learn it
MIN_SCALE = 0.05    # floor for the spread, so a perfectly steady service does not explode


class LatencyBaseline:
    def __init__(self, z_threshold: float = Z_THRESHOLD):
        self.z_threshold = z_threshold
        self._stats: Dict[Service, Tuple[float, float]] = {}  # service -> (median, scale)

    @property
    def services(self):
        return sorted(s.value for s in self._stats)

    def fit(self, events: Iterable[OrderEvent]) -> "LatencyBaseline":
        """Learn normal latency. Pass healthy events only."""
        values: Dict[Service, list] = {}
        for event in events:
            values.setdefault(event.service, []).append(math.log1p(event.latency_ms))
        for service, logs in values.items():
            if len(logs) < MIN_EVENTS:
                continue
            centre = median(logs)
            spread = median(abs(v - centre) for v in logs)
            self._stats[service] = (centre, max(1.4826 * spread, MIN_SCALE))
        return self

    def score(self, event: OrderEvent) -> Optional[float]:
        """z-score of the latency, or None if this service was not learned."""
        stats = self._stats.get(event.service)
        if stats is None:
            return None
        centre, scale = stats
        return (math.log1p(event.latency_ms) - centre) / scale

    def is_anomaly(self, event: OrderEvent) -> bool:
        z = self.score(event)
        return z is not None and z >= self.z_threshold