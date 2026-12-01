# mcp-gateway

Puts a sign-in in front of MCP servers, using
[mcp-auth-proxy](https://github.com/sigbit/mcp-auth-proxy) (OAuth 2.1, one password per server).

| Gateway | MCP container behind it |
|---|---|
| `mcp-gate-gramps` | `gramps-web-mcp` |
| `mcp-gate-paperless` | `Paperless-NGX-MCP` |
| `mcp-gate-nextcloud` | `MCP-Nextcloud` |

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

## Reverse proxy (Pangolin)

For each of the three resources: sign-in **off** (Claude cannot pass it), rules **on**:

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
- To pin the image, run `docker image inspect --format '{{index .RepoDigests 0}}'
  ghcr.io/sigbit/mcp-auth-proxy:2.11.0` and put the result in `docker-compose.yml`.
