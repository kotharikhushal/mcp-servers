# airtrail-mcp

Nothing to run: AirTrail 3.13 and later (Tower runs 3.14.0) has its own MCP server at `/api/mcp`, with
OAuth sign-in and scoped consent. Tools include `airtrail_list_flights`, `airtrail_get_flight`,
`airtrail_create_flight`, `airtrail_update_flight`, `airtrail_delete_flight`, flight tracks, stats,
airports, airlines and visited countries. Delete tools are marked destructive.

## Connect

1. **Pangolin, AirTrail resource** (`airtrail.kkunraid.com`): if its sign-in is on, add a rule above
   the others: **Bypass Auth**, IP Range `160.79.104.0/21` (Claude). AirTrail's own login still
   protects everything, and requests from anywhere else still meet Pangolin's sign-in.
2. Check from home: `curl -s https://airtrail.kkunraid.com/api/mcp` prints a JSON description, and
   `curl -s https://airtrail.kkunraid.com/.well-known/oauth-protected-resource/api/mcp` prints JSON too.
3. **Claude > Settings > Connectors > Add custom connector**: URL
   `https://airtrail.kkunraid.com/api/mcp`, then **Connect**. Sign in to AirTrail and approve the
   consent screen. For write access keep the flight create, update and delete scopes ticked.
4. To revoke later: AirTrail > Settings > Security > connected apps.

Each action needs both your AirTrail role and the approved scopes.
