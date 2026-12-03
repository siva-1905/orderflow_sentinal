"""Run orders through the mock services, injecting faults, and score detection."""
import argparse
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

from contracts.models import OrderEvent
from simulator.mock_services import SERVICES, SUPPORTED, MockService
from simulator.score import score

OUT = Path(__file__).parent / "sample_output"


def run(orders, fault_rate, seed):
    rng = random.Random(seed)
    services = [MockService(name, rng) for name in SERVICES]
    choices = sorted(SUPPORTED) + [("stall", None)]
    events, labels = [], []
    clock = datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc)

    for i in range(orders):
        order = f"ORD-{3001 + i}"
        pick = rng.choice(choices) if rng.random() < fault_rate else None
        stall_after = rng.randint(2, 4) if pick and pick[0] == "stall" else None

        for idx, service in enumerate(services):
            if stall_after is not None and idx == stall_after:
                break
            fault = pick[1] if pick and pick[0] == service.name else None
            at = clock + timedelta(seconds=idx + 1)
            made, ok = service.call(order, at, fault)
            events.extend(made)
            if not ok:
                break

        if pick is None:
            expected = (None, None)
        elif stall_after is not None:
            expected = ("sla_delay", SERVICES[stall_after])
        else:
            expected = SUPPORTED[pick]
        labels.append({
            "order_id": order,
            "scenario": "healthy" if pick is None else f"{pick[0]}_{pick[1]}",
            "expected_failure_type": expected[0],
            "expected_failing_service": expected[1],
        })
        clock += timedelta(minutes=1)

    for n, event in enumerate(events, 1):
        event["event_id"] = f"EVT-M{n:05d}"
    return events, labels


def main():
    parser = argparse.ArgumentParser(description="Fault-injection simulation")
    parser.add_argument("--orders", type=int, default=100)
    parser.add_argument("--fault-rate", type=float, default=0.5)
    parser.add_argument("--seed", type=int, default=3)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    raw, labels = run(args.orders, args.fault_rate, args.seed)
    if args.write:
        (OUT / "events_injected.json").write_text(json.dumps(raw, indent=1), encoding="utf-8")
        (OUT / "labels_injected.json").write_text(json.dumps(labels, indent=1), encoding="utf-8")
    events = [OrderEvent.model_validate(e) for e in raw]
    result = score(events, labels)
    print(f"Orders: {len(labels)}  Events: {len(events)}")
    print(f"Faults found: {result['found']} of {result['expected']}")
    print(f"Missed: {result['missed'] or 'none'}")
    print(f"False alarms: {result['false_alarms'] or 'none'}")


if __name__ == "__main__":
    main()