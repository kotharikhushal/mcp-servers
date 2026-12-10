# mcp-gateway

Puts a sign-in in front of MCP servers, using
[mcp-auth-proxy](https://github.com/sigbit/mcp-auth-proxy) (OAuth 2.1, one password per server).

| Gateway | MCP container behind it |
|---|---|
| `mcp-gate-gramps` | `gramps-web-mcp` |
| `mcp-gate-paperless` | `Paperless-NGX-MCP` |
| `mcp-gate-nextcloud` | `MCP-Nextcloud` |
| `mcp-gate-immich` | `immich-mcp` ([folder](../immich-mcp)) |
| `mcp-gate-dawarich` | `dawarich-mcp` ([folder](../dawarich-mcp)) |
| `mcp-gate-facet` | `facet-mcp` ([folder](../facet-mcp)) |

The last three are installed by `add-servers.sh` (below). Their MCP containers come from this repo's
compose files and never get a port. AirTrail needs no gateway: it has its own sign-in
([`airtrail-mcp`](../airtrail-mcp)).

Each gateway takes over the host port its MCP server used, so reverse proxy routes and
connector addresses stay the same. The MCP containers move to a private network with no
published port, so the gateway is the only way in.

## Install (Unraid terminal)

```bash
mkdir -p /mnt/cache/appdata/mcp-gateway && cd /mnt/cache/appdata/mcp-gateway
for f in docker-compose.yml setup.sh up.sh; do
  curl -fsSLO "https://raw.githubusercontent.com/kotharikhushal/mcp-servers/main/mcp-gateway/$f"
done
bash setup.sh
```

1. `setup.sh` asks for the public addresses, reads the current ports, creates random
   passwords in `.env` and creates the `mcp-private` network.
2. In the Unraid Docker tab, edit each of the three MCP containers: set **Network Type**
   to `mcp-private`, remove the port mapping, and Apply.
3. Run `docker compose pull`, then `bash up.sh`. Each gateway should report
   `OK ... refused (401)`. `up.sh` stops anything that fails its check.
4. Show the passwords with `grep PASSWORD .env` and store them in a password manager.
5. In Claude, reconnect each connector (remove and add it again if reconnect fails).
   On the sign-in page enter that server's password, then **Authorize**.
6. Turn Autostart on for the three MCP containers. The gateways restart on their own.

Never publish a port on the MCP containers again: that bypasses the sign-in.
Each MCP container must reach its app by IP or public address, not by container name.

## Add Immich, Dawarich and Facet (Unraid terminal)

The gateway must already be installed (above). Have the three API keys ready: each server's README
says where to create it.

```bash
cd /mnt/cache/appdata/mcp-gateway
for f in docker-compose.yml add-servers.sh; do
  curl -fsSLO "https://raw.githubusercontent.com/kotharikhushal/mcp-servers/main/mcp-gateway/$f"
done
bash add-servers.sh            # or: bash add-servers.sh facet
```

For each server it creates `/mnt/cache/appdata/<name>-mcp` with its compose file and `.env`, asks for
the API key (hidden, stored only in that `.env`), starts the MCP container on `mcp-private`, adds a
port (9111, 9112, 9113 unless taken), public address and random password to the gateway's `.env`,
starts the gateway and checks for `OK ... refused (401)`. Then add each address in Pangolin (next
section, target `192.168.0.202:<port>`) and connect it in Claude with **Sign in now**.

The new `docker-compose.yml` also carries the image digest pin that was only on Tower before.
The new gateways use compose profiles, so `up.sh` and plain `docker compose up -d` leave them alone.
For the auto-update script, add `/mnt/cache/appdata/dawarich-mcp` and `/mnt/cache/appdata/facet-mcp`
(this repo's images). Leave out `immich-mcp`, which is pinned.

## Reverse proxy (Pangolin)

For each gateway resource: sign-in **off** (Claude cannot pass it), rules **on**:

| Priority | Action | Match | Value |
|---|---|---|---|
| 1 | Bypass Auth | IP Range | `160.79.104.0/21` (Claude) |
| 2 | Bypass Auth | IP | your home public IP |
| 3 | Block Access | Country | all countries |

The sign-in page opens in your own browser, so sign in from home. Using a connected server
works from anywhere, because those requests come from Claude. Update rule 2 if your home IP changes.

## Checks

From home, each address must print `401`:

```bash
curl -s -o /dev/null -w '%{http_code}\n' -X POST https://<address>/mcp
```

From mobile data, the same addresses must be refused by the reverse proxy.

## Notes

- To see the gateways in Unraid's Compose tab (after `up.sh`), add a stack named
  `mcp-gateway` with **External folder** `/mnt/cache/appdata/mcp-gateway`.
- `.env` and `data/` hold passwords and signing keys. Keep them private.
- The login page has no rate limit of its own. Keep the long random passwords.
- The image is pinned by digest in `docker-compose.yml`. To update, pull the new tag, read the release
  notes, and replace the tag and digest (`docker image inspect --format '{{index .RepoDigests 0}}' <image>`).
