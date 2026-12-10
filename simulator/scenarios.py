"""Live scenario runner (Build 1 for the 14 Dec review).

One run = fresh events for one NEW order, pushed through the real pipeline:
detect -> diagnose (rca) -> route by risk -> recover -> verify.
It returns a log per stage, in the shape agreed for POST /scenarios/{name}/run.

Command line (the backend must be running on port 8000):
    python -m simulator.scenarios --list
    python -m simulator.scenarios gateway_timeout
    python -m simulator.scenarios --all
"""
import argparse
import contextlib
import io
import itertools
import sys
import time
from datetime import datetime, timedelta, timezone
from typing import Callable, Dict, List, Optional, Tuple

import httpx

from contracts.models import OrderEvent
from pipeline.loop import DEFAULT_URL, detect_step, diagnose_step
from recovery.auto_run import run_recovery_once

_counter = itertools.count(1)

# A healthy order journey: (service, normal latency in ms), in stage order.
HEALTHY = [("crm", 120), ("oms", 180), ("inventory", 150), ("payment", 900), ("provisioning", 700)]

# (service, status_code, latency_ms, error_message)
Failing = Tuple[str, int, int, str]

HUMAN_STATUSES = {"awaiting_approval", "escalated"}


def _event(order_id, n, seq, service, status, latency, error, when) -> OrderEvent:
    return OrderEvent(
        event_id=f"EVT-{n}-{seq}",
        order_id=order_id,
        service=service,
        status_code=status,
        latency_ms=latency,
        retry_count=0,
        error_message=error,
        timestamp=when,
    )


def _chain(order_id: str, n: int, start: datetime, healthy_stages: int,
           failing: Optional[Failing] = None) -> List[OrderEvent]:
    """Healthy events for the first stages, one second apart, then an optional failing one."""
    events: List[OrderEvent] = []
    for service, latency in HEALTHY[:healthy_stages]:
        when = start + timedelta(seconds=len(events))
        events.append(_event(order_id, n, len(events) + 1, service, 200, latency, None, when))
    if failing:
        service, status, latency, error = failing
        when = start + timedelta(seconds=len(events))
        events.append(_event(order_id, n, len(events) + 1, service, status, latency, error, when))
    return events


def _gateway_timeout(order_id, n, now):
    return _chain(order_id, n, now - timedelta(seconds=10), 4,
                  ("provisioning", 504, 30000, "Gateway Timeout"))


def _validation_reject(order_id, n, now):
    return _chain(order_id, n, now - timedelta(seconds=10), 1,
                  ("oms", 422, 200, "Address validation failed"))


def _uncertain_payment(order_id, n, now):
    return _chain(order_id, n, now - timedelta(seconds=10), 3,
                  ("payment", 504, 30000, "Payment API timeout"))


def _order_delay(order_id, n, now):
    # No failing event. The order simply went silent 5 minutes ago, after 3 stages.
    # The SLA limit is 120 s, so detection raises sla_delay at once; nobody waits.
    return _chain(order_id, n, now - timedelta(minutes=5), 3)

def _request_timeout(order_id, n, now):
    return _chain(order_id, n, now - timedelta(seconds=10), 2,
                  ("inventory", 408, 12000, "Request timed out"))


def _server_error(order_id, n, now):
    return _chain(order_id, n, now - timedelta(seconds=10), 4,
                  ("provisioning", 500, 800, "Internal Server Error"))

SCENARIOS: Dict[str, Tuple[str, Callable]] = {
    "gateway_timeout": ("Gateway timeout (API error)", _gateway_timeout),
    "validation_reject": ("Validation reject (order rejection)", _validation_reject),
    "uncertain_payment": ("Uncertain payment (human case)", _uncertain_payment),
    "order_delay": ("Order delay (SLA)", _order_delay),
        "request_timeout": ("Request timeout (API error)", _request_timeout),
    "server_error": ("Server error (API error)", _server_error),
}


def list_scenarios() -> List[dict]:
    return [{"name": name, "label": label} for name, (label, _) in SCENARIOS.items()]


def _quiet(fn, *args):
    """Run a pipeline step and swallow what it prints."""
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*args)


def _follow(client, url, incident_id, add) -> str:
    """Take one incident through diagnose, route, recover and verify. Returns its final status."""
    path = f"/incidents/{incident_id}"
    inc = client.get(path).json()
    add("detection", "ok", f"{inc['failure_type']} on {inc['failing_service']}")

    _quiet(diagnose_step, url)
    inc = client.get(path).json()
    if inc["status"] == "detected":
        add("diagnosis", "failed", "the incident was not diagnosed")
        return inc["status"]
    add("diagnosis", "ok", f"risk {inc.get('risk_level') or '?'}")
    add("routing", "ok", inc["status"])

    if inc["status"] == "diagnosed":
        _quiet(run_recovery_once, url)
        inc = client.get(path).json()
        attempts = client.get(f"{path}/recovery").json()
        if attempts:
            last = attempts[-1]
            ok = last.get("result") == "success"
            add("recovery", "ok" if ok else "failed",
                f"{last.get('action_type')} attempt {last.get('attempt_number')}: {last.get('result')}")
        else:
            add("recovery", "skipped", "the runner took no action; needs attention")
    elif inc["status"] == "awaiting_approval":
        add("recovery", "waiting", "waits for an operator to approve")
    else:
        add("recovery", "skipped", f"no automatic recovery for status {inc['status']}")

    status = inc["status"]
    if status == "resolved":
        add("verification", "ok", "resolved and verified")
    elif status == "recovering":
        add("verification", "waiting", "recovery recorded, not verified yet")
    elif status == "awaiting_approval":
        add("verification", "waiting", "a person decides the first time")
    else:
        add("verification", "skipped", f"incident is {status}")
    return status


def run_scenario(name: str, url: str = DEFAULT_URL) -> dict:
    """Run one scenario on a brand-new order. Raises KeyError for an unknown name."""
    if name not in SCENARIOS:
        raise KeyError(name)
    _, build = SCENARIOS[name]
    started = time.perf_counter()
    # Fresh IDs on every run, so detection's duplicate check never hides a repeat click.
    n = (time.time_ns() // 1_000_000) % 10**9 + next(_counter)
    order_id = f"ORD-{n}"
    events = build(order_id, n, datetime.now(timezone.utc))

    stages: List[dict] = []

    def add(stage, status, summary):
        stages.append({"stage": stage, "status": status, "summary": summary})

    incident_id = None
    final_status = "not_detected"
    try:
        with httpx.Client(base_url=url, timeout=30) as client:
            created = _quiet(detect_step, client, events)
            add("events", "ok", f"{len(events)} events posted")
            if created:
                incident_id = created[0]
                final_status = _follow(client, url, incident_id, add)
            else:
                add("detection", "failed", "no incident was created")
    except httpx.ConnectError:
        raise
    except Exception as err:  # report the failure in the log instead of crashing the run
        add("pipeline", "failed", f"{type(err).__name__}: {err}")
        final_status = "error"

    return {
        "run_id": f"RUN-{n}",
        "scenario": name,
        "order_id": order_id,
        "incident_id": incident_id,
        "final_status": final_status,
        "needs_human": final_status in HUMAN_STATUSES,
        "duration_ms": int((time.perf_counter() - started) * 1000),
        "stages": stages,
    }


def _print_run(result: dict) -> None:
    print(f"\n{result['scenario']}  order {result['order_id']}  incident {result['incident_id']}")
    for s in result["stages"]:
        print(f"  [{s['status']:<7}] {s['stage']:<12} {s['summary']}")
    print(f"  final: {result['final_status']}   needs_human: {result['needs_human']}   "
          f"({result['duration_ms']} ms)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a live OrderFlow Sentinel scenario")
    parser.add_argument("name", nargs="?", choices=list(SCENARIOS))
    parser.add_argument("--all", action="store_true", help="run all four scenarios")
    parser.add_argument("--list", action="store_true", help="list the scenarios")
    parser.add_argument("--url", default=DEFAULT_URL)
    args = parser.parse_args()

    if args.list:
        for item in list_scenarios():
            print(f"{item['name']:<20} {item['label']}")
        return
    names = list(SCENARIOS) if args.all else ([args.name] if args.name else [])
    if not names:
        parser.error("give a scenario name, or use --all or --list")
    try:
        for name in names:
            _print_run(run_scenario(name, args.url))
    except httpx.ConnectError:
        print(f"Could not reach the backend at {args.url}. Is uvicorn running?")
        sys.exit(1)


if __name__ == "__main__":
    main()
