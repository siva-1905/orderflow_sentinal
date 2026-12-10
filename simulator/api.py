"""Scenario endpoints for the dashboard: GET /scenarios and POST /scenarios/{name}/run."""
import os
import threading

from fastapi import APIRouter

from backend.app.errors import ApiError, error_docs
from pipeline.loop import DEFAULT_URL
from simulator.scenarios import SCENARIOS, list_scenarios, run_scenario

router = APIRouter(tags=["scenarios"])

# The runner calls this same server over HTTP, so it needs the server's own address.
# Only set SENTINEL_URL if uvicorn runs on a port other than 8000.
SELF_URL = os.environ.get("SENTINEL_URL", DEFAULT_URL)

# Detect, diagnose and recover act on the whole database, so two overlapping runs
# would mix their incidents. A second click simply waits for the first to finish.
_run_lock = threading.Lock()


@router.get("/scenarios")
def get_scenarios():
    return list_scenarios()


# Plain "def", not "async def": the runner calls this server back, and an async
# handler would block the server from answering its own requests.
@router.post("/scenarios/{name}/run", responses=error_docs(404))
def run(name: str):
    if name not in SCENARIOS:
        raise ApiError(404, "scenario_not_found", f"unknown scenario: {name}")
    with _run_lock:
        return run_scenario(name, SELF_URL)
