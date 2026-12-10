# dawarich-mcp

Dawarich location history for Claude: read the timeline, stats, visits, places, photos and tracks, and
add or change notes, places, visits and points. Trip tools are included and switch on by themselves once
Dawarich ships its trips API.

No sign-in of its own: it runs only behind `mcp-gate-dawarich` (see [`mcp-gateway`](../mcp-gateway)),
on the `mcp-private` network, with no published port.

## Tools

| Area | Read | Write | Delete (asks first, `confirm=true`) |
|---|---|---|---|
| Overview | `get_stats`, `get_timeline`, `get_insights`, `visited_countries`, `visited_cities`, `search_location_history`, `search_place_names`, `list_photos`, `list_tracks` | | |
| Points | `list_points` | `add_points`, `move_point` | `delete_point` |
| Places | `list_places` | `create_place`, `update_place` | `delete_place` |
| Visits | `list_visits` | `create_visit`, `update_visit` | `delete_visit` |
| Notes | `list_notes` | `create_note`, `update_note` (can attach to a trip) | `delete_note` |
| Trips | `list_trips`, `get_trip` | `create_trip`, `update_trip` | `delete_trip` |

### Trips
Dawarich 1.24.0 (on Tower, Dec 2026) has no `/api/v1/trips` routes: trips exist only in the web page.
The trips API is proposed in [Freika/dawarich#3775](https://github.com/Freika/dawarich/pull/3775).
Until a release includes it, trip tools say so and suggest creating the trip in the web page, then
adding notes to it with `create_note(trip_id=...)` (the number in the trip's address). The server checks
again after a restart, so no code change is needed once Dawarich adds the routes.
Photos from Immich appear on a trip by themselves, from the trip's dates and where they were taken.

## Settings (`.env`)

| Variable | |
|---|---|
| `DAWARICH_URL` | Dawarich by host IP and port, e.g. `http://192.168.0.202:9093` (container names don't resolve on `mcp-private`) |
| `DAWARICH_API_KEY` | Dawarich > Account > API key. Sent only as a bearer header, never in the URL |
| `DAWARICH_TIMEOUT` | Optional, seconds (default 30) |

Install with [`mcp-gateway/add-servers.sh`](../mcp-gateway/add-servers.sh).

## Development
```bash
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q tests && python tests/e2e.py
```
