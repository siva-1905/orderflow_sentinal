"""In-process mock services with fault injection."""
from datetime import timedelta

SERVICES = ["crm", "oms", "inventory", "payment", "provisioning"]

# (service, fault) -> (expected failure type, expected failing service)
SUPPORTED = {
    ("provisioning", "timeout"): ("gateway_timeout", "provisioning"),
    ("payment", "timeout"): ("payment_uncertain", "payment"),
    ("oms", "reject"): ("validation_reject", "oms"),
    ("inventory", "slow"): ("request_timeout", "inventory"),
    ("provisioning", "unavailable"): ("server_error", "provisioning"),
}


class MockService:
    def __init__(self, name, rng):
        self.name = name
        self.rng = rng

    def call(self, order, at, fault=None, top=4500):
        """Return (events, ok). ok=False means the order stops here."""

        def ev(status, latency, retry, message, when):
            return {
                "order_id": order,
                "service": self.name,
                "status_code": status,
                "latency_ms": latency,
                "retry_count": retry,
                "error_message": message,
                "timestamp": when.strftime("%Y-%m-%dT%H:%M:%SZ"),
            }

        if fault is None:
            return [ev(200, self.rng.randint(100, top), 0, None, at)], True
        if fault == "timeout":
            message = "Payment API timeout" if self.name == "payment" else "Gateway Timeout"
            return [ev(504, 30000, 0, message, at)], False
        if fault == "reject":
            latency = self.rng.randint(150, 300)
            return [ev(422, latency, 0, "Address failed validation", at)], False
        if fault == "slow":
            return [ev(200, self.rng.randint(7200, 9000), 0, None, at)], False
        if fault == "unavailable":
            events = [
                ev(503, 800, n, "Service Unavailable", at + timedelta(seconds=10 * n))
                for n in range(3)
            ]
            return events, False
        raise ValueError(f"unknown fault '{fault}'")