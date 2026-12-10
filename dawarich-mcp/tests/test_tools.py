import asyncio
import json

import httpx
import pytest

from app.server import ConfigError, create

ENV = {"DAWARICH_URL": "http://dawarich.test", "DAWARICH_API_KEY": "secret-key"}


class Fake:
    def __init__(self, trips=False):
        self.calls: list[httpx.Request] = []
        self.trips = trips

    def __call__(self, req: httpx.Request) -> httpx.Response:
        self.calls.append(req)
        p = req.url.path
        if p.startswith("/api/v1/trips") and not self.trips:
            return httpx.Response(404, json={"error": "not found"})
        if req.method == "DELETE":
            return httpx.Response(204)
        if req.method in ("POST", "PATCH"):
            return httpx.Response(201 if req.method == "POST" else 200, json={"id": 7, **json.loads(req.content or b"{}")})
        return httpx.Response(200, json={"path": p, "query": dict(req.url.params)})


def call(fake, tool, **args):
    mcp = create(ENV, transport=httpx.MockTransport(fake))
    return asyncio.run(mcp.call_tool(tool, args))


def payload(result):
    content = result[0] if isinstance(result, tuple) else result
    return json.loads(content[0].text)


@pytest.mark.parametrize("env", [{}, {"DAWARICH_URL": "ftp://x", "DAWARICH_API_KEY": "k"},
                                 {"DAWARICH_URL": "http://x"}])
def test_bad_config_refused(env):
    with pytest.raises(ConfigError):
        create(env)


def test_key_in_header_not_url():
    f = Fake()
    payload(call(f, "get_timeline", start_at="2026-11-01", end_at="2026-11-02"))
    r = f.calls[0]
    assert r.headers["authorization"] == "Bearer secret-key"
    assert "secret-key" not in str(r.url)
    assert r.url.params["start_at"] == "2026-11-01"


def test_create_note_attached_to_trip():
    f = Fake()
    out = payload(call(f, "create_note", noted_at="2026-11-02T10:00:00Z", body="Lunch by the lake", trip_id=12))
    body = json.loads(f.calls[0].content)
    assert body == {"note": {"noted_at": "2026-11-02T10:00:00Z", "body": "Lunch by the lake",
                             "attachable_type": "Trip", "attachable_id": 12}}
    assert out["id"] == 7


def test_add_points_builds_geojson():
    f = Fake()
    call(f, "add_points", points=[{"latitude": 51.25, "longitude": -0.76, "timestamp": "2026-11-02T10:00:00Z"}])
    loc = json.loads(f.calls[0].content)["locations"][0]
    assert loc["geometry"]["coordinates"] == [-0.76, 51.25]
    assert loc["properties"]["timestamp"] == "2026-11-02T10:00:00Z"


def test_delete_needs_confirm():
    f = Fake()
    with pytest.raises(Exception, match="confirm=true"):
        call(f, "delete_note", note_id=3)
    assert not f.calls
    call(f, "delete_note", note_id=3, confirm=True)
    assert f.calls[0].method == "DELETE" and f.calls[0].url.path == "/api/v1/notes/3"


def test_trips_explain_when_api_missing():
    f = Fake(trips=False)
    with pytest.raises(Exception, match="no trips API"):
        call(f, "create_trip", name="Lake District", started_at="2026-11-01", ended_at="2026-11-03")
    assert all(r.method == "GET" for r in f.calls)


def test_trips_work_when_api_present():
    f = Fake(trips=True)
    out = payload(call(f, "create_trip", name="Lake District", started_at="2026-11-01T08:00:00Z",
                       ended_at="2026-11-03T20:00:00Z", description="Walks and lakes"))
    post = [r for r in f.calls if r.method == "POST"][0]
    assert json.loads(post.content) == {"trip": {"name": "Lake District", "started_at": "2026-11-01T08:00:00Z",
                                                 "ended_at": "2026-11-03T20:00:00Z", "description": "Walks and lakes"}}
    assert out["id"] == 7


def test_update_visit_rejects_bad_status():
    with pytest.raises(Exception, match="status must be"):
        call(Fake(), "update_visit", visit_id=1, status="maybe")


def test_errors_never_echo_key():
    def boom(req):
        return httpx.Response(401)
    with pytest.raises(Exception) as e:
        call(boom, "get_stats")
    assert "secret-key" not in str(e.value)


def test_says_original_request_was_https():
    f = Fake()
    payload(call(f, "get_stats"))
    assert f.calls[0].headers["x-forwarded-proto"] == "https"


def test_redirect_is_an_error_not_ok():
    def redirect(req):
        return httpx.Response(301, headers={"Location": "https://dawarich.test" + req.url.path})
    with pytest.raises(Exception, match="redirected"):
        out = call(redirect, "get_stats")
        text = (out[0] if isinstance(out, tuple) else out)[0].text
        raise RuntimeError(text)
