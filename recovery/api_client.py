
"""HTTP client for the OrderFlow Sentinel recovery API."""

from typing import Any, Optional

import httpx


class RecoveryAPIError(Exception):
    """An error returned by the recovery backend API."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        response_body: Any = None,
    ):
        self.status_code = status_code
        self.code = code
        self.response_body = response_body
        super().__init__(message)


class RecoveryAPIClient:
    """Client for reading incidents and managing recovery actions."""

    def __init__(self, client: httpx.Client):
        # The caller owns the HTTP client and its lifecycle.
        self.client = client

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[dict] = None,
        json_body: Optional[dict] = None,
    ) -> Any:
        response = self.client.request(
            method,
            path,
            params=params,
            json=json_body,
        )

        try:
            body = response.json()
        except ValueError:
            body = None

        if response.is_error:
            error = body if isinstance(body, dict) else {}
            raise RecoveryAPIError(
                status_code=response.status_code,
                code=error.get("code", "http_error"),
                message=error.get("message", response.text),
                response_body=body,
            )

        return body

    def list_diagnosed_incidents(self) -> Any:
        return self._request(
            "GET",
            "/incidents",
            params={"status": "diagnosed"},
        )

    def get_incident(self, incident_id: str) -> Any:
        return self._request("GET", f"/incidents/{incident_id}")

    def get_resolution(self, incident_id: str) -> Any:
        """Get the saved human resolution for an incident, if one exists."""
        return self._request(
            "GET",
            f"/incidents/{incident_id}/resolution",
        )

    def get_events(
        self,
        order_id: str,
        service: Optional[str] = None,
    ) -> Any:
        """Get events for an order, optionally filtered by service."""
        params = {"order_id": order_id}

        if service is not None:
            params["service"] = service

        return self._request(
            "GET",
            "/events",
            params=params,
        )

    def post_event(self, event: dict) -> Any:
        """Post a simulated downstream event."""
        return self._request(
            "POST",
            "/events",
            json_body=event,
        )

    def get_order_timeline(self, order_id: str) -> Any:
        return self._request(
            "GET",
            f"/orders/{order_id}/timeline",
        )

    def get_recovery_attempts(self, incident_id: str) -> Any:
        return self._request(
            "GET",
            f"/incidents/{incident_id}/recovery",
        )

    def check_recovery(
        self,
        incident_id: str,
        payload: dict,
    ) -> Any:
        """Check whether a recovery attempt is allowed before execution."""
        return self._request(
            "POST",
            f"/incidents/{incident_id}/recovery/check",
            json_body=payload,
        )

    def record_recovery(
        self,
        incident_id: str,
        payload: dict,
    ) -> Any:
        return self._request(
            "POST",
            f"/incidents/{incident_id}/recovery",
            json_body=payload,
        )

    def verify_recovery(
        self,
        incident_id: str,
        attempt_number: int,
    ) -> Any:
        """Verify an existing successful recovery attempt."""

        if attempt_number < 1:
            raise ValueError("attempt_number must be at least 1")

        return self._request(
            "POST",
            f"/incidents/{incident_id}/recovery/{attempt_number}/verify",
        )
