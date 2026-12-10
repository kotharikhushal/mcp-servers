"""Small Facet /api/v1 client. The key goes in the Authorization header, never in the URL."""
from __future__ import annotations

import time
from typing import Any

import httpx


class FacetError(RuntimeError):
    """An error whose message is safe to show to the user (it never contains the API key)."""


class Facet:
    def __init__(self, base_url: str, api_key: str, timeout: float = 30.0,
                 transport: httpx.BaseTransport | None = None, retry_wait_cap: float = 10.0):
        self._http = httpx.Client(
            base_url=base_url.rstrip("/") + "/api/v1",
            headers={"Authorization": f"Bearer {api_key}", "Accept": "application/json"},
            timeout=timeout, transport=transport, follow_redirects=False)
        self._cap = retry_wait_cap

    def request(self, method: str, path: str, json: Any = None) -> Any:
        for attempt in range(3):
            try:
                r = self._http.request(method, path, json=json)
            except httpx.HTTPError as e:
                raise FacetError(f"Could not reach Facet: {type(e).__name__}") from None
            if r.status_code == 429 and attempt < 2:  # Facet allows about one request a second
                try:
                    wait = float(r.headers.get("retry-after", "1"))
                except ValueError:
                    wait = 1.0
                time.sleep(min(max(wait, 0.0), self._cap))
                continue
            break
        if r.status_code == 401:
            raise FacetError("Facet refused the API key (401). Check FACET_API_KEY.")
        if r.status_code == 403:
            raise FacetError("Facet says this key lacks the scope for that (403). Create a key with the needed "
                             "read:/write: scopes in Facet > API Keys.")
        if r.status_code == 404:
            raise FacetError(f"Not found (404): {method} {path}. Drafts and private items can't be read through "
                             "the API, and a private profile returns 404.")
        if r.status_code >= 400:
            raise FacetError(f"Facet returned {r.status_code}: {r.text[:500]}")
        if r.status_code == 204 or not r.content:
            return {"ok": True}
        try:
            return r.json()
        except ValueError:
            return {"ok": True, "text": r.text[:2000]}
