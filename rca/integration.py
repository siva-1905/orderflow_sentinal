
"""Integrate the RCA engine with the OrderFlow Sentinel backend."""

import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from contracts.models import DiagnosisIn, Incident, OrderEvent
from rca.engine import diagnose


DEFAULT_BACKEND_URL = "http://127.0.0.1:8000"
REQUEST_TIMEOUT = 10


class BackendIntegrationError(Exception):
    """Raised when communication with the backend fails."""


def _request_json(
    url: str,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
) -> Any:
    """Send an HTTP request and return its JSON response."""

    data = None

    headers = {
        "Accept": "application/json",
    }

    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    request = Request(
        url=url,
        data=data,
        headers=headers,
        method=method,
    )

    try:
        with urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            response_body = response.read().decode("utf-8")

            if not response_body:
                return None

            return json.loads(response_body)

    except HTTPError as error:
        error_body = error.read().decode("utf-8", errors="replace")
        raise BackendIntegrationError(
            f"Backend returned HTTP {error.code}: {error_body}"
        ) from error

    except URLError as error:
        raise BackendIntegrationError(
            f"Could not connect to backend: {error.reason}"
        ) from error

    except TimeoutError as error:
        raise BackendIntegrationError(
            "Backend request timed out."
        ) from error

    except json.JSONDecodeError as error:
        raise BackendIntegrationError(
            "Backend returned an invalid JSON response."
        ) from error


def fetch_incidents(
    backend_url: str = DEFAULT_BACKEND_URL,
) -> list[Incident]:
    """Fetch all incidents stored in the backend."""

    url = f"{backend_url.rstrip('/')}/incidents"

    response = _request_json(url)

    if not isinstance(response, list):
        raise BackendIntegrationError(
            "Backend returned an unexpected response "
            "while fetching incidents."
        )

    return [
        Incident.model_validate(item)
        for item in response
    ]


def fetch_incident(
    incident_id: str,
    backend_url: str = DEFAULT_BACKEND_URL,
) -> Incident:
    """Fetch an incident from the backend."""

    url = f"{backend_url.rstrip('/')}/incidents/{incident_id}"

    response = _request_json(url)

    return Incident.model_validate(response)


def fetch_order_events(
    order_id: str,
    backend_url: str = DEFAULT_BACKEND_URL,
) -> list[OrderEvent]:
    """Fetch all available events associated with an order."""

    url = (
        f"{backend_url.rstrip('/')}/events"
        f"?order_id={order_id}"
        "&limit=1000"
    )

    response = _request_json(url)

    return [
        OrderEvent.model_validate(event)
        for event in response
    ]


def submit_diagnosis(
    incident_id: str,
    diagnosis: DiagnosisIn,
    backend_url: str = DEFAULT_BACKEND_URL,
) -> Incident:
    """Submit an RCA diagnosis to the backend."""

    url = (
        f"{backend_url.rstrip('/')}"
        f"/incidents/{incident_id}/diagnosis"
    )

    payload = diagnosis.model_dump(mode="json")

    response = _request_json(
        url=url,
        method="POST",
        payload=payload,
    )

    return Incident.model_validate(response)


def diagnose_incident(
    incident_id: str,
    backend_url: str = DEFAULT_BACKEND_URL,
) -> Incident:
    """
    Fetch incident data, run RCA, and submit the diagnosis.

    Returns the updated incident from the backend.
    """

    incident = fetch_incident(
        incident_id=incident_id,
        backend_url=backend_url,
    )

    events = fetch_order_events(
        order_id=incident.order_id,
        backend_url=backend_url,
    )

    diagnosis = diagnose(
        incident=incident,
        events=events,
    )

    return submit_diagnosis(
        incident_id=incident_id,
        diagnosis=diagnosis,
        backend_url=backend_url,
    )
