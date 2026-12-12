"""Shadow mode: run the baseline NEXT TO the rules and compare. Creates no incidents.

Run from the project root:
    python -m detection.ml.shadow
    python -m detection.ml.shadow --log          # also write logs/shadow.log (JSON lines)

The data is simulated, so the numbers describe how the simulator is built. They
are not accuracy on real traffic.
"""
import argparse
import json
from typing import Dict, List

from contracts.models import OrderEvent
from detection.logging_setup import LOG_DIR
from detection.ml.baseline import LatencyBaseline
from detection.ml.simulate import make_events
from detection.rules import classify_event


def compare(events: List[OrderEvent], baseline: LatencyBaseline) -> List[dict]:
    """One row per event: what the rules say and what the baseline says."""
    rows = []
    for event in events:
        z = baseline.score(event)
        rows.append(
            {
                "event_id": event.event_id,
                "order_id": event.order_id,
                "service": event.service.value,
                "status_code": event.status_code,
                "latency_ms": event.latency_ms,
                "rules_flag": classify_event(event) is not None,
                "model_flag": baseline.is_anomaly(event),
                "z_score": None if z is None else round(z, 2),
            }
        )
    return rows


def count(rows: List[dict], labels: Dict[str, str], flag_key: str) -> dict:
    """Caught, missed and false alarms for one system, against the injected labels."""
    caught = sum(1 for r in rows if r[flag_key] and labels[r["event_id"]] != "healthy")
    missed = sum(1 for r in rows if not r[flag_key] and labels[r["event_id"]] != "healthy")
    false_alarms = sum(1 for r in rows if r[flag_key] and labels[r["event_id"]] == "healthy")
    return {"caught": caught, "missed": missed, "false_alarms": false_alarms}


def early_warnings(rows: List[dict], labels: Dict[str, str]) -> int:
    """Real faults the baseline flagged and the rules did not."""
    return sum(
        1
        for r in rows
        if r["model_flag"] and not r["rules_flag"] and labels[r["event_id"]] != "healthy"
    )


def run_report(seed: int = 7, write_log: bool = False) -> str:
    train, _ = make_events(n_orders=300, fault_rate=0.0, seed=seed)
    test, labels = make_events(n_orders=300, fault_rate=0.08, seed=seed + 1)
    baseline = LatencyBaseline().fit(e for e in train if classify_event(e) is None)
    rows = compare(test, baseline)

    faults = [v for v in labels.values() if v != "healthy"]
    rules = count(rows, labels, "rules_flag")
    model = count(rows, labels, "model_flag")

    if write_log:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOG_DIR / "shadow.log", "w", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row) + "\n")

    lines = [
        "SIMULATED DATA ONLY. These numbers show how the simulator is built,",
        "not accuracy on real traffic. The model is shadow-only: it creates no incidents.",
        "",
        f"Training events (healthy simulated period): {len(train)}",
        f"Test events: {len(test)}   injected faults: {len(faults)} "
        f"(hard {faults.count('hard')}, degraded {faults.count('degraded')})",
        "",
        f"{'':22}{'caught':>8}{'missed':>8}{'false alarms':>14}",
        f"{'Rules':22}{rules['caught']:>8}{rules['missed']:>8}{rules['false_alarms']:>14}",
        f"{'Baseline (shadow)':22}{model['caught']:>8}{model['missed']:>8}{model['false_alarms']:>14}",
        "",
        f"Early warnings (baseline flagged a real fault the rules did not): "
        f"{early_warnings(rows, labels)}",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Shadow comparison: rules vs baseline")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--log", action="store_true", help="write logs/shadow.log")
    args = parser.parse_args()
    print(run_report(seed=args.seed, write_log=args.log))


if __name__ == "__main__":
    main()