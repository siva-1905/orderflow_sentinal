"""Offline check of the matcher against the simulator. ALL DATA IS SIMULATED.

Run from the project root:   python -m detection.ml.matcher_eval

The simulator labels say what KIND of fault each order has. They do not say what the
right FIX is, so the fixes below are ASSUMED for this test (ASSUMED_ACTION). Treat the
result as a sanity check of the idea, not as accuracy.

Two experiments
1. Leave one kind out: remove the saved fix for one kind of incident, as if it had
   never been fixed by a person, and see what the matcher suggests from the rest.
2. Unseen service: the same kinds of failure on a service that has no saved fix.
In both, the backend's exact lookup (failure type + service) finds nothing, so today
a person would handle the case.
"""
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Tuple

from contracts.models import OrderEvent
from detection.detector import detect_all
from detection.ml.matcher import FixMatcher, PastFix, case_text, to_case
from simulator.generate import build

# ASSUMED fixes, for this test only. Payment is left out on purpose (it has its own policy).
ASSUMED_ACTION = {
    "gateway_timeout": "retry",
    "request_timeout": "retry",
    "server_error": "retry",
    "validation_reject": "resubmit",
    "sla_delay": "escalate",
}


def _first_incident_per_kind(events: List[OrderEvent]) -> Dict[Tuple[str, str], object]:
    kinds: Dict[Tuple[str, str], object] = {}
    for inc in detect_all(events, now=datetime(2026, 12, 2, tzinfo=timezone.utc)):
        key = (inc.failure_type.value, inc.failing_service.value)
        if key[0] in ASSUMED_ACTION:
            kinds.setdefault(key, inc)
    return kinds


def _fix_from(inc, n: int) -> PastFix:
    case = to_case(inc)
    return PastFix(case.failure_type, case.failing_service, ASSUMED_ACTION[case.failure_type],
                   f"INC-SIM{n}", case_text(case))


def _ev(order, n, service, status, latency, at, message=None) -> OrderEvent:
    return OrderEvent(event_id=f"EVT-P{order}-{n}", order_id=f"ORD-{order}", service=service,
                      status_code=status, latency_ms=latency, error_message=message, timestamp=at)


def _probes() -> List[Tuple[str, List[OrderEvent], datetime]]:
    t = datetime(2026, 12, 10, 9, 0, 0, tzinfo=timezone.utc)
    later = t + timedelta(minutes=10)
    return [
        ("504 on oms", [_ev(9001, 1, "crm", 200, 120, t), _ev(9001, 2, "oms", 504, 30000, t + timedelta(seconds=1), "Gateway Timeout")], t),
        ("503 x3 on inventory", [_ev(9002, i + 1, "inventory", 503, 800, t + timedelta(seconds=10 * i), "Service Unavailable") for i in range(3)], t),
        ("slow 200 on oms", [_ev(9003, 1, "oms", 200, 7500, t)], t),
        ("422 on inventory", [_ev(9004, 1, "inventory", 422, 200, t, "Address failed validation")], t),
        ("stalled after crm", [_ev(9005, 1, "crm", 200, 120, t)], later),
    ]


def run_report(rounds: int = 3, seed: int = 7) -> str:
    raw, _labels = build(rounds, seed)
    kinds = _first_incident_per_kind([OrderEvent.model_validate(e) for e in raw])
    fixes = {k: _fix_from(inc, i) for i, (k, inc) in enumerate(kinds.items(), 1)}

    lines = [
        "SIMULATED DATA AND ASSUMED FIXES. A sanity check of the idea, not accuracy.",
        "Shadow only: the matcher suggests and changes nothing. payment_uncertain is never matched.",
        "",
        "Experiment 1: leave one kind out (exact lookup finds nothing for the removed kind)",
        f"{'incident kind':36}{'suggested from':34}{'sim':>6}  {'action':9}{'assumed':9}ok",
    ]
    agree = covered = 0
    for key, inc in kinds.items():
        rest = [f for k, f in fixes.items() if k != key]
        hit = FixMatcher(rest).suggest(to_case(inc))
        assumed = ASSUMED_ACTION[key[0]]
        name = f"{key[0]} / {key[1]}"
        if hit:
            s = hit[0]
            ok = s.action_type == assumed
            covered += 1
            agree += ok
            lines.append(f"{name:36}{s.from_failure_type + ' / ' + s.from_service:34}{s.similarity:>6.2f}  {s.action_type:9}{assumed:9}{'yes' if ok else 'NO'}")
        else:
            lines.append(f"{name:36}{'no suggestion':34}{'':>6}  {'-':9}{assumed:9}-")
    lines.append(f"Suggestion made for {covered} of {len(kinds)} kinds; matches the assumed action in {agree} of {covered}.")

    matcher = FixMatcher(list(fixes.values()))
    lines += ["", "Experiment 2: same kinds of failure on a service with no saved fix",
              f"{'probe':24}{'detected as':34}{'suggested from':34}{'sim':>6}  action"]
    made = 0
    for label, events, now in _probes():
        incs = detect_all(events, now=now)
        if not incs:
            lines.append(f"{label:24}{'not detected':34}")
            continue
        case = to_case(incs[0])
        hit = matcher.suggest(case)
        det = f"{case.failure_type} / {case.failing_service}"
        if hit:
            made += 1
            s = hit[0]
            lines.append(f"{label:24}{det:34}{s.from_failure_type + ' / ' + s.from_service:34}{s.similarity:>6.2f}  {s.action_type}")
        else:
            lines.append(f"{label:24}{det:34}{'no suggestion':34}")
    lines.append(f"Suggestion made for {made} of {len(_probes())} probes. Whether they are RIGHT is not tested: the simulator has no ground-truth fixes.")
    return "\n".join(lines)


def main() -> None:
    print(run_report())


if __name__ == "__main__":
    main()