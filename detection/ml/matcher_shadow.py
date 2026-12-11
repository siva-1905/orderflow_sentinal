"""Live shadow run: read the backend, suggest fixes, change NOTHING.

Run with the backend running:   python -m detection.ml.matcher_shadow
Only GET requests are made. For every incident the backend's exact lookup has no saved
fix for (so today a person would handle it), the matcher prints what it would suggest.
Rows are also written to logs/matcher_shadow.log as JSON lines.
"""
import argparse
import json
import sys
from typing import List

import httpx

from detection.logging_setup import LOG_DIR
from detection.ml.matcher import FixMatcher, PastFix, case_text, to_case

DEFAULT_URL = "http://127.0.0.1:8000"
DONE = {"resolved"}


def build_matcher(incidents: List[dict], resolutions: List[dict]) -> FixMatcher:
    """Past fixes = the backend's saved resolutions, with their source incident's evidence."""
    by_id = {i["incident_id"]: i for i in incidents}
    fixes = []
    for res in resolutions:
        source = by_id.get(res["source_incident_id"])
        if source is None:
            continue
        fixes.append(PastFix(res["failure_type"], res["failing_service"], res["action_type"],
                             res["source_incident_id"], case_text(to_case(source)), res.get("notes")))
    return FixMatcher(fixes)


def shadow_rows(incidents: List[dict], resolutions: List[dict]) -> List[dict]:
    matcher = build_matcher(incidents, resolutions)
    known = {(r["failure_type"], r["failing_service"]) for r in resolutions}
    rows = []
    for inc in incidents:
        if inc["status"] in DONE or (inc["failure_type"], inc["failing_service"]) in known:
            continue  # resolved already, or the exact lookup already covers it
        hit = matcher.suggest(to_case(inc))
        rows.append({
            "incident_id": inc["incident_id"],
            "order_id": inc["order_id"],
            "failure_type": inc["failure_type"],
            "failing_service": inc["failing_service"],
            "status": inc["status"],
            "suggestion": None if not hit else {
                "action_type": hit[0].action_type,
                "similarity": hit[0].similarity,
                "from_incident": hit[0].source_incident_id,
                "from": f"{hit[0].from_failure_type} / {hit[0].from_service}",
            },
        })
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Shadow similarity matcher (read-only)")
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--no-log", action="store_true")
    args = parser.parse_args()
    try:
        incidents = httpx.get(f"{args.url}/incidents", timeout=10).json()
        resolutions = httpx.get(f"{args.url}/resolutions", timeout=10).json()
    except httpx.ConnectError:
        print(f"Could not reach the backend at {args.url}. Is uvicorn running?")
        sys.exit(1)

    rows = shadow_rows(incidents, resolutions)
    print(f"{len(incidents)} incidents, {len(resolutions)} saved fixes, "
          f"{len(rows)} without an exact saved fix. Shadow only: nothing was changed.\n")
    for r in rows:
        s = r["suggestion"]
        tail = "no similar past fix" if s is None else (
            f"would suggest {s['action_type']} (similarity {s['similarity']}, from {s['from_incident']}: {s['from']})")
        print(f"{r['incident_id']}  {r['failure_type']} / {r['failing_service']}  [{r['status']}]  {tail}")
    if not args.no_log:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOG_DIR / "matcher_shadow.log", "w", encoding="utf-8") as handle:
            for r in rows:
                handle.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()