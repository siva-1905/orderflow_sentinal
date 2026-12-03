"""Generate order events and ground-truth labels for the demo scenarios."""
import argparse
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

SERVICES = ["crm", "oms", "inventory", "payment", "provisioning"]
OUT = Path(__file__).parent / "sample_output"


def build(rounds, seed, noisy=False, shuffle=False):
    rng = random.Random(seed)
    events, labels = [], []
    clock = datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc)
    order_no = 2000

    def add(order, service, status, latency, retry, message, at):
        events.append({
            "event_id": f"EVT-S{len(events) + 1:04d}",
            "order_id": order,
            "service": service,
            "status_code": status,
            "latency_ms": latency,
            "retry_count": retry,
            "error_message": message,
            "timestamp": at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        })

    def good(order, count, at, top=400):
        for i, service in enumerate(SERVICES[:count]):
            latency = rng.randint(100, top)
            add(order, service, 200, latency, 0, None, at + timedelta(seconds=i + 1))

    def healthy(order, at):
        good(order, 5, at, top=4500 if noisy else 400)

    def provisioning_504(order, at):
        good(order, 4, at)
        add(order, "provisioning", 504, 30000, 0, "Gateway Timeout", at + timedelta(seconds=5))

    def payment_uncertain(order, at):
        add(order, "payment", 504, 30000, 0, "Payment API timeout", at)

    def validation_reject(order, at):
        add(order, "oms", 422, rng.randint(150, 300), 0, "Address failed validation", at)

    def request_timeout(order, at):
        add(order, "inventory", 200, rng.randint(7200, 9000), 0, None, at)

    def server_error(order, at):
        for retry in range(3):
            when = at + timedelta(seconds=10 * retry)
            add(order, "provisioning", 503, 800, retry, "Service Unavailable", when)

    def sla_delay(order, at):
        good(order, 3, at)

    scenarios = [
        ("healthy", healthy, None, None),
        ("provisioning_504", provisioning_504, "gateway_timeout", "provisioning"),
        ("payment_uncertain", payment_uncertain, "payment_uncertain", "payment"),
        ("validation_reject", validation_reject, "validation_reject", "oms"),
        ("request_timeout", request_timeout, "request_timeout", "inventory"),
        ("server_error", server_error, "server_error", "provisioning"),
        ("sla_delay", sla_delay, "sla_delay", "payment"),
    ]

    for _ in range(rounds):
        for name, make, failure_type, service in scenarios:
            order_no += 1
            order = f"ORD-{order_no}"
            make(order, clock)
            labels.append({
                "order_id": order,
                "scenario": name,
                "expected_failure_type": failure_type,
                "expected_failing_service": service,
            })
            clock += timedelta(minutes=1)
    if shuffle:
        rng.shuffle(events)
    return events, labels


def main():
    parser = argparse.ArgumentParser(description="Generate simulated order events")
    parser.add_argument("--rounds", type=int, default=1)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()
    events, labels = build(args.rounds, args.seed)
    OUT.mkdir(exist_ok=True)
    (OUT / "events.json").write_text(json.dumps(events, indent=1), encoding="utf-8")
    (OUT / "labels.json").write_text(json.dumps(labels, indent=1), encoding="utf-8")
    print(f"Wrote {len(events)} events and {len(labels)} labels to {OUT}")


if __name__ == "__main__":
    main()