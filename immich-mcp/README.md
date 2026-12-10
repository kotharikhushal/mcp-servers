# immich-mcp

Third-party server: [barryw/ImmichMCP](https://github.com/barryw/ImmichMCP) `v3.3.5`, for Immich 3.x
(Tower runs 3.4.2). Search (smart, metadata, OCR, faces), assets, albums, people, tags, shared links and
activities, with full write access. Destructive operations need `confirm: true` and bulk operations
default to a dry run.

No sign-in of its own: it runs only behind `mcp-gate-immich` (see [`mcp-gateway`](../mcp-gateway)),
on the `mcp-private` network, with no published port.

Settings in `docker-compose.yml`:
- `IMMICH_TOOL_MODE=gateway`: grouped tools, recommended for remote clients.
- `DOWNLOAD_MODE=base64`, up to 5 MB: pictures come back inline, because Immich's own links point at
  the internal address and Claude can't open them.

`.env`: `IMMICH_BASE_URL` (host IP and port), `IMMICH_API_KEY` (Immich > Account settings > API keys,
all permissions), `MCP_PUBLIC_URL` (the gateway's public address).

## Pin and update
The version is pinned. After the first pull, add the digest:
```bash
docker image inspect --format '{{index .RepoDigests 0}}' ghcr.io/barryw/immichmcp:v3.3.5
```
To update, change the tag after reading the release notes, then `docker compose pull && docker compose up -d`.
Do not add this folder to the auto-update script.

Install with [`mcp-gateway/add-servers.sh`](../mcp-gateway/add-servers.sh).
