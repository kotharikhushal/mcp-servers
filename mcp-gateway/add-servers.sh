#!/bin/bash
# Adds the Immich, Dawarich and Facet MCP servers behind their own gateways.
# Safe to run again: it skips anything already set up.
#   bash add-servers.sh            all three
#   bash add-servers.sh facet      only the ones named
set -euo pipefail
cd "$(dirname "$0")"
GATEWAY_DIR=$PWD
APPDATA=/mnt/cache/appdata
RAW=https://raw.githubusercontent.com/kotharikhushal/mcp-servers/main
[ -e .env ] || { echo "Run setup.sh first (the gateway's .env is missing)."; exit 1; }
docker network inspect mcp-private >/dev/null 2>&1 || docker network create mcp-private >/dev/null

declare -A PORT=([immich]=9111 [dawarich]=9112 [facet]=9113)
declare -A KEYVAR=([immich]=IMMICH_API_KEY [dawarich]=DAWARICH_API_KEY [facet]=FACET_API_KEY)
declare -A KEYHELP=(
  [immich]="Immich > Account settings > API keys > New API key, all permissions"
  [dawarich]="Dawarich > Account (top right) > API key"
  [facet]="Facet admin > API Keys > every read: and write: scope, no allowed origins"
)
servers=("$@"); [ ${#servers[@]} -eq 0 ] && servers=(immich dawarich facet)

envget() { sed -n "s/^$1=//p" "$2" | tail -1; }
port_free() { ! ss -Hltn "sport = :$1" | grep -q . && ! docker ps --format '{{.Ports}}' | grep -q ":$1->"; }

failed=0
for s in "${servers[@]}"; do
  [ -n "${PORT[$s]:-}" ] || { echo "Unknown server '$s' (use immich, dawarich or facet)."; exit 1; }
  S=${s^^}
  dir=$APPDATA/$s-mcp
  echo "== $s"

  # 1. The MCP server itself, on mcp-private only.
  mkdir -p "$dir"
  (cd "$dir" && curl -fsSLo docker-compose.yml "$RAW/$s-mcp/docker-compose.yml" \
              && curl -fsSLo .env.example "$RAW/$s-mcp/.env.example")
  if [ ! -e "$dir/.env" ]; then
    (umask 077 && cp "$dir/.env.example" "$dir/.env")
  fi
  if [ -z "$(envget "${KEYVAR[$s]}" "$dir/.env")" ]; then
    echo "API key needed: ${KEYHELP[$s]}"
    read -r -s -p "Paste the $s API key (hidden): " key; echo
    [ -n "$key" ] || { echo "No key given, skipping $s."; failed=1; continue; }
    sed -i "s|^${KEYVAR[$s]}=.*|${KEYVAR[$s]}=$key|" "$dir/.env"
    unset key
  fi
  chmod 600 "$dir/.env"
  (cd "$dir" && docker compose pull -q && docker compose up -d)

  # 2. Its gateway settings in the gateway's .env.
  if [ -z "$(envget "${S}_GATE_PASSWORD" .env)" ]; then
    port=${PORT[$s]}
    while ! port_free "$port"; do
      read -r -p "Port $port is in use. Host port for mcp-gate-$s: " port
    done
    read -r -p "Public address for $s [https://$s-mcp.kkunraid.com]: " url
    url=${url:-https://$s-mcp.kkunraid.com}; url=${url%/}; url=${url%/mcp}
    [[ $url =~ ^https://[A-Za-z0-9.-]+$ ]] || { echo "Address must look like https://name.example.com"; exit 1; }
    umask 077
    printf '%s_PORT=%s\n%s_URL=%s\n%s_GATE_PASSWORD=%s\n' "$S" "$port" "$S" "$url" "$S" "$(openssl rand -hex 24)" >> .env
  fi

  # 3. Refuse to start the gateway if the server can be reached around it.
  ports=$(docker inspect -f '{{range $p, $b := .HostConfig.PortBindings}}{{range $b}}{{.HostPort}} {{end}}{{end}}' "$s-mcp")
  nets=$(docker inspect -f '{{range $n, $c := .NetworkSettings.Networks}}{{$n}} {{end}}' "$s-mcp")
  if [ -n "${ports// /}" ] || [ "${nets// /}" != "mcp-private" ]; then
    echo "FAILED $s: $s-mcp must have no port mapping and only the mcp-private network (ports '$ports', networks '$nets'). Stopping it."
    docker stop "$s-mcp" >/dev/null; failed=1; continue
  fi

  docker compose --profile "$s" up -d "$s"
  port=$(envget "${S}_PORT" .env)
  code=000
  for _ in $(seq 1 30); do
    code=$(curl -s -o /dev/null -w '%{http_code}' -m 5 -X POST "http://127.0.0.1:${port}/mcp" || true)
    [ "$code" != "000" ] && break
    sleep 2
  done
  if [ "$code" = "401" ]; then
    echo "OK $s: gateway on port $port refuses requests without sign-in (401)."
  else
    echo "FAILED $s: expected 401, got $code. Stopping the gateway."
    docker compose --profile "$s" logs --tail 20 "$s" || true
    docker compose --profile "$s" stop "$s" >/dev/null; failed=1
  fi
  cd "$GATEWAY_DIR"
done

echo
echo "Passwords for the Claude sign-in page:  grep GATE_PASSWORD $GATEWAY_DIR/.env"
exit $failed
