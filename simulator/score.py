"""Score detection against the simulator's ground-truth labels."""
import json
from pathlib import Path

from contracts.models import OrderEvent
from detection.detector import detect_all

OUT = Path(__file__).parent / "sample_output"


def plain(value):
    return getattr(value, "value", value)


def score(events, labels):
    expected = {
        label["order_id"]: (label["expected_failure_type"], label["expected_failing_service"])
        for label in labels
        if label["expected_failure_type"]
    }
    detected = [
        (i.order_id, plain(i.failure_type), plain(i.failing_service))
        for i in detect_all(events)
    ]
    found = {o for o, t, s in detected if expected.get(o) == (t, s)}
    return {
        "expected": len(expected),
        "found": len(found),
        "missed": sorted(o for o in expected if o not in found),
        "false_alarms": [d for d in detected if expected.get(d[0]) != (d[1], d[2])],
    }


def main():
    raw = json.loads((OUT / "events.json").read_text(encoding="utf-8"))
    events = [OrderEvent.model_validate(item) for item in raw]
    labels = json.loads((OUT / "labels.json").read_text(encoding="utf-8"))
    result = score(events, labels)
    print(f"Faults found: {result['found']} of {result['expected']}")
    print(f"Missed: {result['missed'] or 'none'}")
    print(f"False alarms: {result['false_alarms'] or 'none'}")


if __name__ == "__main__":
    main()