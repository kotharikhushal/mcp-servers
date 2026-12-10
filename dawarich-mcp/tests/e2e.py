"""End-to-end check: real server process, mock Dawarich API, real MCP client over HTTP.

Run from the project root:  python tests/e2e.py
"""
import asyncio
import json
import os
import subprocess
import sys
import threading
import time

import httpx
import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

try:
    from mcp.client.streamable_http import streamablehttp_client as http_client
except ImportError:  # newer 1.x name
    from mcp.client.streamable_http import streamable_http_client as http_client
from mcp import ClientSession

API_PORT, APP_PORT = 9201, 8766
KEY = "e2e-secret-dawarich-key"
seen: list[dict] = []
checks: list[tuple[str, bool]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    checks.append((name, ok))
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail and not ok else ""))


async def api(request: Request):
    body = await request.body()
    seen.append({"method": request.method, "path": request.url.path, "auth": request.headers.get("authorization"),
                 "query": str(request.url.query), "body": json.loads(body) if body else None})
    if request.headers.get("authorization") != f"Bearer {KEY}":
        return Response(status_code=401)
    if request.url.path.startswith("/api/v1/trips"):
        return JSONResponse({"error": "Not found"}, status_code=404)
    if request.method == "POST":
        return JSONResponse({"id": 41, **json.loads(body)["note"]}, status_code=201)
    return JSONResponse({"totalDistanceKm": 1234, "totalCountriesVisited": 9})


def serve_api() -> None:
    app = Starlette(routes=[Route("/api/v1/{rest:path}", api, methods=["GET", "POST", "PATCH", "DELETE"])])
    uvicorn.Server(uvicorn.Config(app, port=API_PORT, log_level="warning")).run()


async def main() -> int:
    threading.Thread(target=serve_api, daemon=True).start()
    env = dict(os.environ, DAWARICH_URL=f"http://127.0.0.1:{API_PORT}", DAWARICH_API_KEY=KEY, PORT=str(APP_PORT))
    proc = subprocess.Popen([sys.executable, "-m", "app.server"], env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT)
    try:
        async with httpx.AsyncClient() as c:
            for _ in range(50):
                try:
                    if (await c.get(f"http://127.0.0.1:{APP_PORT}/healthz")).status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
                await asyncio.sleep(0.2)
            check("health endpoint answers", (await c.get(f"http://127.0.0.1:{APP_PORT}/healthz")).json() == {"ok": True})
            r = await c.post(f"http://127.0.0.1:{APP_PORT}/mcp", headers={"Host": "dawarich-mcp.example.com",
                             "Accept": "application/json, text/event-stream"},
                             json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
                                 "protocolVersion": "2025-06-18", "capabilities": {},
                                 "clientInfo": {"name": "e2e", "version": "1"}}})
            check("accepts the public Host header the gateway forwards", r.status_code == 200, str(r.status_code))

        async with http_client(f"http://127.0.0.1:{APP_PORT}/mcp") as (read, write, *_):
            async with ClientSession(read, write) as s:
                await s.initialize()
                names = {t.name for t in (await s.list_tools()).tools}
                check("tools listed", {"get_stats", "create_note", "create_trip", "add_points"} <= names, str(names))
                stats = await s.call_tool("get_stats", {})
                check("read tool returns data", "1234" in stats.content[0].text, stats.content[0].text)
                note = await s.call_tool("create_note", {"noted_at": "2026-11-02T10:00:00Z", "body": "Hello", "trip_id": 5})
                check("create_note sent to Dawarich", not note.isError and seen[-1]["method"] == "POST"
                      and seen[-1]["body"]["note"]["attachable_id"] == 5, str(seen[-1]))
                trip = await s.call_tool("create_trip", {"name": "x", "started_at": "2026-11-01", "ended_at": "2026-11-02"})
                check("create_trip explains the missing trips API", trip.isError and "no trips API" in trip.content[0].text,
                      trip.content[0].text)
                gone = await s.call_tool("delete_note", {"note_id": 41})
                check("delete without confirm is refused", gone.isError and not any(x["method"] == "DELETE" for x in seen))
        check("key sent only as a bearer header", all(KEY not in x["query"] for x in seen)
              and all(x["auth"] == f"Bearer {KEY}" for x in seen))
    finally:
        proc.terminate()
        try:
            logs = proc.communicate(timeout=5)[0].decode()
        except subprocess.TimeoutExpired:
            proc.kill(); logs = ""
        check("server logs contain no key", KEY not in logs)
    failed = [n for n, ok in checks if not ok]
    print(f"\n{len(checks) - len(failed)}/{len(checks)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
