#!/bin/bash
# Starts each gateway only if its MCP server can no longer be reached around it,
# then checks that an unauthenticated request is refused.
set -euo pipefail
cd "$(dirname "$0")"
[ -e .env ] || { echo "Run setup.sh first."; exit 1; }

failed=0
for pair in gramps:gramps-web-mcp:GRAMPS_PORT paperless:Paperless-NGX-MCP:PAPERLESS_PORT nextcloud:MCP-Nextcloud:NEXTCLOUD_PORT; do
  IFS=: read -r service container port_var <<<"$pair"
  ports=$(docker inspect -f '{{range $p, $b := .HostConfig.PortBindings}}{{range $b}}{{.HostPort}} {{end}}{{end}}' "$container")
  nets=$(docker inspect -f '{{range $n, $c := .NetworkSettings.Networks}}{{$n}} {{end}}' "$container")
  if [ -n "${ports// /}" ] || [ "${nets// /}" != "mcp-private" ]; then
    echo "SKIPPED $service: $container must have no port mapping and only the mcp-private network."
    echo "        Now: ports '${ports}' networks '${nets}'. Stopping it."
    docker compose stop "$service" >/dev/null 2>&1 || true
    docker stop "$container" >/dev/null
    failed=1
    continue
  fi

  docker start "$container" >/dev/null
  docker compose up -d "$service"
  port=$(sed -n "s/^${port_var}=//p" .env)
  code=000
  for _ in $(seq 1 30); do
    code=$(curl -s -o /dev/null -w '%{http_code}' -m 5 -X POST "http://127.0.0.1:${port}/mcp" || true)
    [ "$code" != "000" ] && break
    sleep 2
  done
  if [ "$code" = "401" ]; then
    echo "OK $service: requests without sign-in are refused (401)."
  else
    echo "FAILED $service: expected 401, got $code. Stopping the gateway."
    docker compose logs --tail 20 "$service" || true
    docker compose stop "$service" >/dev/null
    failed=1
  fi
done
exit $failed
