"""Automatic pipeline: detect, diagnose, route by risk, recover, report."""
import argparse
import httpx
import os
from pathlib import Path
import sys
import time

from contracts.enums import IncidentStatus
from detection.detector import detect_all
from detection.run_demo import DEFAULT_FILE, load_events
from rca.integration import BackendIntegrationError, diagnose_incident, fetch_incidents
from recovery.auto_run import run_recovery_once

DEFAULT_URL = os.getenv("SENTINEL_URL", "http://127.0.0.1:8000")


def detect_step(client, events):
    """Send events, then create only the incidents that do not exist yet."""
    for event in events:
        client.post("/events", json=event.model_dump(mode="json")).raise_for_status()
    known = {
        (i["order_id"], i["failure_type"], i["failing_service"])
        for i in client.get("/incidents").json()
    }
    created = []
    for inc in detect_all(events):
        key = (inc.order_id, inc.failure_type.value, inc.failing_service.value)
        if key in known:
            continue
        response = client.post("/incidents", json=inc.model_dump(mode="json"))
        response.raise_for_status()
        known.add(key)
        incident_id = response.json()["incident_id"]
        created.append(incident_id)
        print(f"  {incident_id}: new {inc.failure_type.value} on {inc.failing_service.value}")
    return created


def diagnose_step(url):
    """Diagnose every incident that is still 'detected', using the RCA module."""
    done = []
    for inc in fetch_incidents(url):
        if inc.status != IncidentStatus.DETECTED:
            continue
        try:
            updated = diagnose_incident(inc.incident_id, url)
        except BackendIntegrationError as err:
            print(f"  {inc.incident_id}: diagnosis failed: {err}")
            continue
        risk = updated.risk_level.value if updated.risk_level else "?"
        print(f"  {inc.incident_id}: risk {risk} -> {updated.status.value}")
        done.append(inc.incident_id)
    return done


def verify_fix(incident):
    """Stand-in: the simulated fix counts as verified. Member 5's runner replaces this."""
    return True


def recover_step(client):
    """Recover every 'diagnosed' incident. The backend rules decide what is allowed."""
    results = []
    for item in client.get("/incidents").json():
        if item["status"] != "diagnosed":
            continue
        incident_id = item["incident_id"]
        resolution = client.get(f"/incidents/{incident_id}/resolution").json()
        action = resolution["action_type"] if resolution else "retry"
        source = f" (recorded fix from {resolution['source_incident_id']})" if resolution else ""
        attempt = len(client.get(f"/incidents/{incident_id}/recovery").json()) + 1
        response = client.post(
            f"/incidents/{incident_id}/recovery",
            json={
                "action_type": action,
                "attempt_number": attempt,
                "automatic": True,
                "result": "success",
                "verified": verify_fix(item),
                "idempotency_key": f"auto-{incident_id}-{attempt}",
                "notes": (resolution or {}).get("notes") or "automatic recovery",
            },
        )
        if response.status_code == 200:
            status = response.json()["incident"]["status"]
            print(f"  {incident_id}: {action}{source} -> {status}")
            results.append(incident_id)
        else:
            code = response.json().get("code", response.status_code)
            print(f"  {incident_id}: not recovered automatically ({code})")
    return results


def main():
    parser = argparse.ArgumentParser(description="Automatic detect, diagnose and recover loop")
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    parser.add_argument("--loops", type=int, default=1)
    parser.add_argument("--interval", type=int, default=5)
    parser.add_argument("--standin", action="store_true", help="use the built-in simulated recovery instead of recovery.auto_run")
    args = parser.parse_args()
    events = load_events(args.file)
    try:
        with httpx.Client(base_url=args.url, timeout=10) as client:
            for n in range(args.loops):
                print(f"Round {n + 1}")
                print(" detect")
                detect_step(client, events)
                print(" diagnose")
                diagnose_step(args.url)
                print(" recover")
                if args.standin:
                    recover_step(client)
                else:
                    run_recovery_once(args.url)
                if n + 1 < args.loops:
                    time.sleep(args.interval)
    except httpx.ConnectError:
        print(f"Could not reach the backend at {args.url}. Is uvicorn running?")
        sys.exit(1)


if __name__ == "__main__":
    main()