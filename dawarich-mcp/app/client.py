"""Small Dawarich API client. The API key goes in the Authorization header, never in the URL."""
from __future__ import annotations

from typing import Any

import httpx


class DawarichError(RuntimeError):
    """An error whose message is safe to show to the user (it never contains the API key)."""


class Dawarich:
    def __init__(self, base_url: str, api_key: str, timeout: float = 30.0,
                 transport: httpx.BaseTransport | None = None):
        self._http = httpx.Client(
            base_url=base_url.rstrip("/") + "/api/v1",
            # Dawarich with APPLICATION_PROTOCOL=https redirects plain-http requests (301).
            # This client talks to it on the LAN, so it says the original request was https.
            headers={"Authorization": f"Bearer {api_key}", "Accept": "application/json",
                     "X-Forwarded-Proto": "https"},
            timeout=timeout, transport=transport, follow_redirects=False)
        self._trips_supported: bool | None = None

    def request(self, method: str, path: str, *, params: dict[str, Any] | None = None,
                json: Any = None) -> Any:
        params = {k: v for k, v in (params or {}).items() if v is not None}
        try:
            r = self._http.request(method, path, params=params or None, json=json)
        except httpx.HTTPError as e:
            raise DawarichError(f"Could not reach Dawarich: {type(e).__name__}") from None
        if r.status_code == 401:
            raise DawarichError("Dawarich refused the API key (401). Check DAWARICH_API_KEY.")
        if r.status_code == 404:
            raise DawarichError(f"Not found (404): {method} {path}")
        if 300 <= r.status_code < 400:
            raise DawarichError(
                f"Dawarich redirected the request ({r.status_code}) instead of answering. "
                "Check DAWARICH_URL and Dawarich's APPLICATION_HOSTS / APPLICATION_PROTOCOL.")
        if r.status_code >= 400:
            raise DawarichError(f"Dawarich returned {r.status_code}: {r.text[:500]}")
        if r.status_code == 204 or not r.content:
            return {"ok": True}
        try:
            return r.json()
        except ValueError:
            return {"ok": True, "text": r.text[:2000]}

    def get(self, path: str, **params: Any) -> Any:
        return self.request("GET", path, params=params)

    def trips_supported(self) -> bool:
        """True once this Dawarich version has the /api/v1/trips routes (Freika/dawarich PR #3775)."""
        if self._trips_supported is None:
            try:
                r = self._http.get("/trips", params={"per_page": 1})
            except httpx.HTTPError:
                return False  # don't cache a network failure
            if 300 <= r.status_code < 400:
                return False  # a redirect says nothing about the route; don't cache it
            self._trips_supported = r.status_code not in (404, 405)
        return self._trips_supported
