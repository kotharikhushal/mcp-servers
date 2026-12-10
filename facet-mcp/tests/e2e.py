"""End-to-end check: real server process, mock Facet API, real MCP client over HTTP.

Run from the project root:  python tests/e2e.py
"""
import asyncio
import json
import os
import subprocess
import sys
import threading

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

API_PORT, APP_PORT = 9202, 8767
KEY = "facet_e2esecretkey"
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
    if request.method == "DELETE":
        return Response(status_code=204)
    if request.method in ("POST", "PATCH"):
        return JSONResponse({"id": "rec1", **json.loads(body)}, status_code=201 if request.method == "POST" else 200)
    if request.url.path.endswith("/profile"):
        return JSONResponse({"name": "Khushal", "headline": "QA Lead"})
    return JSONResponse({"data": [{"id": "rec1", "company": "SITA"}]})


def serve_api() -> None:
    app = Starlette(routes=[Route("/api/v1/{rest:path}", api, methods=["GET", "POST", "PATCH", "DELETE"])])
    uvicorn.Server(uvicorn.Config(app, port=API_PORT, log_level="warning")).run()


async def main() -> int:
    threading.Thread(target=serve_api, daemon=True).start()
    env = dict(os.environ, FACET_URL=f"http://127.0.0.1:{API_PORT}", FACET_API_KEY=KEY, PORT=str(APP_PORT))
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

        async with http_client(f"http://127.0.0.1:{APP_PORT}/mcp") as (read, write, *_):
            async with ClientSession(read, write) as s:
                await s.initialize()
                names = {t.name for t in (await s.list_tools()).tools}
                check("18 tools listed", len(names) == 18, str(sorted(names)))
                prof = await s.call_tool("get_profile", {})
                check("profile read", "QA Lead" in prof.content[0].text, prof.content[0].text)
                post = await s.call_tool("create_post", {"fields": {"title": "Hello", "content": "Body"}})
                check("post created as draft", not post.isError and seen[-1]["body"].get("is_draft") is True, str(seen[-1]))
                upd = await s.call_tool("update_experience", {"record_id": "rec1", "fields": {"title": "Lead Test Engineer"}})
                check("experience updated", not upd.isError and seen[-1]["method"] == "PATCH"
                      and seen[-1]["path"] == "/api/v1/experience/rec1", str(seen[-1]))
                bad = await s.call_tool("update_profile", {"fields": {"owner": "x"}})
                check("unknown field refused before calling Facet", bad.isError and seen[-1]["method"] == "PATCH"
                      and seen[-1]["path"] != "/api/v1/profile")
                gone = await s.call_tool("delete_post", {"record_id": "rec1"})
                check("delete without confirm is refused", gone.isError and not any(x["method"] == "DELETE" for x in seen))
                gone = await s.call_tool("delete_post", {"record_id": "rec1", "confirm": True})
                check("delete with confirm goes through", not gone.isError and seen[-1]["method"] == "DELETE")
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
