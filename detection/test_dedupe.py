import json

import httpx

from contracts.enums import FailureCategory, FailureType, Service
from contracts.models import IncidentCreate, OrderEvent
from detection.dedupe import existing_keys, key_of, only_new
from detection.detector import detect_all
from detection.run_demo import DEFAULT_FILE


def make_incident(order="ORD-1025", service=Service.PROVISIONING, failure=FailureType.GATEWAY_TIMEOUT):
    return IncidentCreate(
        order_id=order,
        category=FailureCategory.API_ERROR,
        failure_type=failure,
        failing_service=service,
        evidence=["x"],
    )


class FakeResponse:
    def __init__(self, data):
        self._data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self._data


def test_incident_already_in_the_backend_is_skipped():
    incident = make_incident()
    assert only_new([incident], {key_of(incident)}) == []


def test_new_incident_is_kept():
    other = make_incident(order="ORD-1026")
    assert only_new([other], {key_of(make_incident())}) == [other]


def test_repeats_inside_one_run_are_dropped():
    assert len(only_new([make_incident(), make_incident()], set())) == 1


def test_running_the_pipeline_twice_creates_no_duplicates():
    events = [OrderEvent.model_validate(x) for x in json.loads(DEFAULT_FILE.read_text(encoding="utf-8"))]
    first = only_new(detect_all(events), set())
    assert len(first) > 0
    known = {key_of(i) for i in first}  # what the backend now holds
    assert only_new(detect_all(events), known) == []


def test_existing_keys_reads_the_backend_and_ignores_status(monkeypatch):
    backend_data = [
        {"order_id": "ORD-1025", "failing_service": "provisioning",
         "failure_type": "gateway_timeout", "status": "resolved"},
    ]
    monkeypatch.setattr(httpx, "get", lambda url, timeout=None: FakeResponse(backend_data))
    keys = existing_keys("http://127.0.0.1:8000")
    assert keys == {("ORD-1025", "provisioning", "gateway_timeout")}
    # a resolved incident still blocks a new copy
    assert only_new([make_incident()], keys) == []