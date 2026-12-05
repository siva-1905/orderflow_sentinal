"""Demo: read sample events, detect failures, send incidents to the backend.

Run from the project root (the folder that contains `contracts` and `backend`):

    python -m detection.run_demo --dry-run     # detect only, nothing is sent
    python -m detection.run_demo               # send to the running backend
"""
import argparse
import json
import sys
from pathlib import Path
from typing import List

import httpx

from contracts.models import OrderEvent
from detection.dedupe import existing_keys, only_new
from detection.detector import detect_all
from detection.logging_setup import LOG_FILE, get_logger, log_event, log_incident
from detection.rules import classify_event

DEFAULT_FILE = Path(__file__).parent / "sample_events.json"


def load_events(path: Path) -> List[OrderEvent]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [OrderEvent.model_validate(item) for item in raw]


def main() -> None:
    parser = argparse.ArgumentParser(description="OrderFlow Sentinel failure detection demo")
    parser.add_argument("--url", default="http://127.0.0.1:8000", help="backend address")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE, help="events JSON file")
    parser.add_argument("--dry-run", action="store_true", help="detect only, do not send")
    args = parser.parse_args()

    events = load_events(args.file)
    incidents = detect_all(events)
    print(f"Read {len(events)} events, detected {len(incidents)} incidents.\n")

    logger = get_logger()
    for event in events:
        log_event(logger, event, classify_event(event))
    for inc in incidents:
        log_incident(logger, inc)
    print(f"JSON logs written to {LOG_FILE}\n")

    if args.dry_run:
        for inc in incidents:
            print(f"{inc.order_id}  {inc.failure_type.value}  ({inc.failing_service.value})")
            for line in inc.evidence:
                print(f"    - {line}")
        print("\nDry run: nothing was sent.")
        return

    try:
        with httpx.Client(base_url=args.url, timeout=10) as client:
            for event in events:
                client.post("/events", json=event.model_dump(mode="json")).raise_for_status()
            print(f"Sent {len(events)} events to POST /events")

            fresh = only_new(incidents, existing_keys(args.url))
            skipped = len(incidents) - len(fresh)
            if skipped:
                print(f"Skipped {skipped} incidents that already exist in the backend.")

            for inc in fresh:
                response = client.post("/incidents", json=inc.model_dump(mode="json"))
                response.raise_for_status()
                created = response.json()
                print(
                    f"Created {created['incident_id']}: {inc.order_id} "
                    f"{inc.failure_type.value} ({inc.failing_service.value})"
                )
    except httpx.ConnectError:
        print(f"Could not reach the backend at {args.url}. Is uvicorn running?")
        sys.exit(1)
    except httpx.HTTPStatusError as err:
        print(f"Backend rejected a request: {err.response.status_code} {err.response.text}")
        sys.exit(1)

    print(f"\nDone. Open {args.url}/docs and run GET /incidents to see them.")


if __name__ == "__main__":
    main()