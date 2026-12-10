# facet-mcp

[Facet](https://github.com/jesposito/facet) (self-hosted personal site) for Claude: read and change the
profile, work experience, projects, posts and skills through Facet's `/api/v1`.

No sign-in of its own: it runs only behind `mcp-gate-facet` (see [`mcp-gateway`](../mcp-gateway)),
on the `mcp-private` network, with no published port.

## Tools (18)

| Item | Tools |
|---|---|
| Profile | `get_profile`, `update_profile` |
| Experience | `list_experience`, `create_experience`, `update_experience`, `delete_experience` |
| Projects | `list_projects`, `create_project`, `update_project`, `delete_project` |
| Posts | `list_posts`, `create_post`, `update_post`, `delete_post` |
| Skills | `list_skills`, `create_skill`, `update_skill`, `delete_skill` |

- Create and update take a `fields` object. Only the fields Facet accepts are allowed; anything else is
  refused instead of being silently ignored.
- New posts, projects and experience are created as **drafts** unless `is_draft=false` is passed, and
  `visibility` defaults to `public`.
- Delete is permanent and needs `confirm=true` after asking the user.
- Facet's API has no talks or views, and list calls return only public, published items (no drafts).
- Facet allows about one API request a second; a `429` is retried with its `Retry-After`.

## Settings (`.env`)

| Variable | |
|---|---|
| `FACET_URL` | Facet by host IP and port, e.g. `http://192.168.0.202:9107` |
| `FACET_API_KEY` | Facet admin > API Keys. Tick every `read:` and `write:` scope, leave allowed origins empty. Starts with `facet_`. Sent only as a bearer header |
| `FACET_TIMEOUT` | Optional, seconds (default 30) |

Every write shows up in Facet's audit log (Settings > Audit Log) with the key's label.

Install with [`mcp-gateway/add-servers.sh`](../mcp-gateway/add-servers.sh).

## Development
```bash
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q tests && python tests/e2e.py
```
