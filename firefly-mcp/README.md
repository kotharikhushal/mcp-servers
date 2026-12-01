# firefly-mcp

Lets Claude read and change data in Firefly III. Runs the third-party image
[`YakupEmreYerli/mcp-firefly-iii`](https://github.com/YakupEmreYerli/mcp-firefly-iii) 1.4.0.

Sign-in is built into the server: OAuth, approved with `MCP_AUTH_PASSWORD`.

## Before you start
Back up the Firefly III database. This connector can delete data.

## Install on Unraid
1. Create `/mnt/user/appdata/firefly-mcp` and copy `docker-compose.yml` and `.env.example` into it.
2. In that folder:
   ```bash
   cp .env.example .env && chmod 600 .env
   mkdir -p data && chown 1000:1000 data
   nano .env          # fill in FIREFLY_API_TOKEN and MCP_AUTH_PASSWORD
   docker compose pull
   ```
3. Pin the image: run
   `docker image inspect ghcr.io/yakupemreyerli/mcp-firefly-iii:1.4.0 --format '{{index .RepoDigests 0}}'`
   and put the result in the `image:` line.
4. Start and check:
   ```bash
   docker compose up -d
   docker compose run --rm firefly-mcp doctor
   curl -s http://localhost:9105/health     # expect "auth":"oauth-builtin"
   ```
   The public address checks in `doctor` pass only after the next section.

## Pangolin
- Resource `firefly-mcp.kkunraid.com` to `http://192.168.0.202:9105`.
- Pangolin sign-in **off** (Claude cannot pass it; the server has its own).
- Allow `160.79.104.0/21` (Claude) through CrowdSec and geo-blocking.
- Recommended: allow only that range and your home address, and block the rest. Anyone who can
  reach the server can open its sign-in page.

Check that an unauthenticated request is refused. This must print `401`:
```bash
curl -s -o /dev/null -w '%{http_code}\n' -X POST https://firefly-mcp.kkunraid.com/mcp
```
Run it from an address your rules allow; a blocked address gets Pangolin's refusal instead.

## Claude
1. Settings, Connectors, Add custom connector: `https://firefly-mcp.kkunraid.com/mcp`.
   If Claude reports a resource mismatch, use the address without `/mcp`.
2. Enter the password on the sign-in page. Only do this for a sign-in you started yourself:
   the page does not say who is asking.
3. Tool permissions: `firefly_query`, `firefly_list_operations` and `firefly_get_schema` always allow;
   `firefly_mutate` and `firefly_destructive` ask every time.

## Updating
Read the release notes, change the version and digest in `docker-compose.yml`, then
`docker compose pull && docker compose up -d`.
