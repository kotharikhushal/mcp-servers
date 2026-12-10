"""Facet MCP server (streamable HTTP, stateless).

It has no sign-in of its own: run it only behind mcp-gateway, on the private network, with no published port.
"""
from __future__ import annotations

import logging
import os
from typing import Mapping
from urllib.parse import urlparse

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.requests import Request
from starlette.responses import JSONResponse

from . import tools
from .client import Facet


class ConfigError(RuntimeError):
    pass


def create(env: Mapping[str, str], transport=None) -> FastMCP:
    url = (env.get("FACET_URL") or "").strip().rstrip("/")
    key = (env.get("FACET_API_KEY") or "").strip()
    if urlparse(url).scheme not in ("http", "https") or not urlparse(url).netloc:
        raise ConfigError("FACET_URL must be an http or https address, e.g. http://192.168.0.202:9107")
    if not key.startswith("facet_"):
        raise ConfigError("FACET_API_KEY is required and starts with facet_ (Facet admin > API Keys)")
    mcp = FastMCP(
        "facet",
        instructions=("Khushal's public personal site (Facet): profile, work experience, projects, posts, skills. "
                      "Everything published here is public: show the user new or changed text before publishing, "
                      "and create posts as drafts unless told otherwise. Deleting needs the user's go-ahead and "
                      "confirm=true. Facet allows about one API request a second."),
        host=env.get("HOST", "0.0.0.0"), port=int(env.get("PORT", "8000")),
        log_level="WARNING", stateless_http=True, json_response=True,
        # Reached only through the gateway on a private network, which forwards the public Host header.
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
    tools.register(mcp, Facet(url, key, float(env.get("FACET_TIMEOUT", "30")), transport=transport))

    @mcp.custom_route("/healthz", methods=["GET"])
    async def healthz(_: Request) -> JSONResponse:
        return JSONResponse({"ok": True})

    return mcp


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    try:
        mcp = create(os.environ)
    except ConfigError as e:
        raise SystemExit(f"Config error: {e}") from None
    mcp.run(transport="streamable-http")


if __name__ == "__main__":
    main()
