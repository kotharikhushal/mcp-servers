#!/bin/bash
# Writes .env (addresses, ports, new random passwords) and creates the private network.
# Run this BEFORE removing the port mappings, so the current ports can be read.
set -euo pipefail
cd "$(dirname "$0")"

if [ -e .env ]; then
  echo ".env already exists. Delete it first if you want new settings and passwords."
  exit 1
fi

current_port() {
  docker inspect -f '{{range $p, $b := .HostConfig.PortBindings}}{{range $b}}{{.HostPort}} {{end}}{{end}}' "$1" | awk '{print $1}'
}

ask_port() { # name container
  local port
  port=$(current_port "$2")
  while ! [[ $port =~ ^[0-9]+$ ]]; do
    read -r -p "$1: host port Pangolin points at: " port
  done
  echo "$port"
}

ask_url() { # name default
  local url
  while true; do
    read -r -p "$1: public address${2:+ [$2]}: " url
    url=${url:-$2}
    url=${url%/}
    url=${url%/mcp}
    [[ $url =~ ^https://[A-Za-z0-9.-]+$ ]] && break
    echo "Enter it like https://name.example.com" >&2
  done
  echo "$url"
}

gramps_port=$(ask_port Gramps gramps-web-mcp)
paperless_port=$(ask_port Paperless Paperless-NGX-MCP)
nextcloud_port=$(ask_port Nextcloud MCP-Nextcloud)
gramps_url=$(ask_url Gramps https://gramps-mcp.kkunraid.com)
paperless_url=$(ask_url Paperless "")
nextcloud_url=$(ask_url Nextcloud "")
gramps_pw=$(openssl rand -hex 24)
paperless_pw=$(openssl rand -hex 24)
nextcloud_pw=$(openssl rand -hex 24)

umask 077
cat > .env <<ENV
GRAMPS_PORT=$gramps_port
GRAMPS_URL=$gramps_url
GRAMPS_GATE_PASSWORD=$gramps_pw
PAPERLESS_PORT=$paperless_port
PAPERLESS_URL=$paperless_url
PAPERLESS_GATE_PASSWORD=$paperless_pw
NEXTCLOUD_PORT=$nextcloud_port
NEXTCLOUD_URL=$nextcloud_url
NEXTCLOUD_GATE_PASSWORD=$nextcloud_pw
ENV

docker network inspect mcp-private >/dev/null 2>&1 || docker network create mcp-private >/dev/null

echo
echo "Done. Now edit each of these in the Unraid Docker tab, then Apply:"
echo "  gramps-web-mcp, Paperless-NGX-MCP, MCP-Nextcloud"
echo "  1. Network Type: mcp-private"
echo "  2. Remove the port mapping"
echo "Then run: bash up.sh"
