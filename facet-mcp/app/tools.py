"""MCP tools for Facet (personal site): profile, experience, projects, posts and skills."""
from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from .client import Facet, FacetError

READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)
WRITE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=True)
DELETE = ToolAnnotations(readOnlyHint=False, destructiveHint=True, idempotentHint=True, openWorldHint=True)

# Writable fields, from Facet docs/API.md. Facet silently ignores anything else, so we refuse it instead.
FIELDS: dict[str, set[str]] = {
    "posts": {"title", "slug", "excerpt", "content", "tags", "visibility", "is_draft", "published_at"},
    "projects": {"title", "slug", "summary", "description", "experience", "tech_stack", "links", "categories",
                 "visibility", "is_draft", "is_featured", "sort_order"},
    "skills": {"name", "category", "proficiency", "visibility", "sort_order"},
    "experience": {"company", "title", "location", "start_date", "end_date", "description", "bullets", "skills",
                   "visibility", "is_draft", "sort_order"},
    "profile": {"name", "headline", "location", "summary", "contact_email", "contact_links", "visibility"},
}
HAS_DRAFT = {"posts", "projects", "experience"}
SINGULAR = {"posts": "post", "projects": "project", "skills": "skill", "experience": "experience entry"}


def _check(collection: str, fields: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(fields, dict) or not fields:
        raise FacetError("Give at least one field to set.")
    unknown = sorted(set(fields) - FIELDS[collection])
    if unknown:
        raise FacetError(f"Facet can't set {unknown} on {collection}. Allowed: {sorted(FIELDS[collection])}")
    return fields


def _id(record_id: str) -> str:
    rid = (record_id or "").strip()
    if not rid or not rid.replace("_", "").isalnum():
        raise FacetError("record_id must be the id from a list result.")
    return rid


def register(mcp: FastMCP, facet: Facet) -> None:
    @mcp.tool(annotations=READ)
    def get_profile() -> Any:
        """Name, headline, summary and location shown on the site."""
        return facet.request("GET", "/profile")

    @mcp.tool(annotations=WRITE)
    def update_profile(fields: dict[str, Any]) -> Any:
        """Change the profile. Fields: name, headline, location, summary, contact_email, contact_links, visibility.
        Only the fields given change. This is public on the site: show the user the new text first."""
        return facet.request("PATCH", "/profile", json=_check("profile", fields))

    for collection in ("experience", "projects", "posts", "skills"):
        _register_collection(mcp, facet, collection)


def _register_collection(mcp: FastMCP, facet: Facet, collection: str) -> None:
    one = SINGULAR[collection]
    allowed = ", ".join(sorted(FIELDS[collection]))
    draft_note = (" New items are saved as drafts (is_draft=true) unless you pass is_draft=false; "
                  "visibility defaults to public. Publishing is visible to everyone: confirm with the user first."
                  if collection in HAS_DRAFT else " visibility defaults to public.")

    def list_items() -> Any:
        return facet.request("GET", f"/{collection}")

    def create_item(fields: dict[str, Any]) -> Any:
        body = dict(_check(collection, fields))
        body.setdefault("visibility", "public")
        if collection in HAS_DRAFT:
            body.setdefault("is_draft", True)
        return facet.request("POST", f"/{collection}", json=body)

    def update_item(record_id: str, fields: dict[str, Any]) -> Any:
        return facet.request("PATCH", f"/{collection}/{_id(record_id)}", json=_check(collection, fields))

    def delete_item(record_id: str, confirm: bool = False) -> Any:
        if not confirm:
            raise FacetError(f"Not deleted. Deleting a {one} is permanent: ask the user, then call again with confirm=true.")
        return facet.request("DELETE", f"/{collection}/{_id(record_id)}")

    mcp.add_tool(list_items, name=f"list_{collection}", annotations=READ,
                 description=f"List {collection} on the site (only public, published items; drafts are not returned).")
    mcp.add_tool(create_item, name=f"create_{collection}" if collection == "experience" else f"create_{collection[:-1]}",
                 annotations=WRITE, description=f"Add a {one}. Fields: {allowed}.{draft_note}")
    mcp.add_tool(update_item, name=f"update_{collection}" if collection == "experience" else f"update_{collection[:-1]}",
                 annotations=WRITE, description=f"Change a {one} by id. Only the fields given change. Fields: {allowed}.")
    mcp.add_tool(delete_item, name=f"delete_{collection}" if collection == "experience" else f"delete_{collection[:-1]}",
                 annotations=DELETE, description=f"Permanently delete a {one} by id. Ask the user first; pass confirm=true.")
