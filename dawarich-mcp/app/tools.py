"""MCP tools for Dawarich: read location history, and add or change notes, places, visits, points and trips."""
from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from .client import Dawarich, DawarichError

READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)
WRITE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False)
DELETE = ToolAnnotations(readOnlyHint=False, destructiveHint=True, idempotentHint=True, openWorldHint=False)

TRIPS_MISSING = ("This Dawarich version has no trips API (/api/v1/trips), so trips can't be created or "
                 "changed from here yet. Create the trip in Dawarich's web page (Trips > New trip) and give "
                 "me its number from the address bar: I can then add notes to it with create_note "
                 "(attachable_type='Trip'). Trip tools start working on their own after a Dawarich update "
                 "that adds the trips API.")


def _drop_none(d: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in d.items() if v is not None}


def _confirm(confirm: bool, what: str) -> None:
    if not confirm:
        raise DawarichError(f"Not deleted. {what} can't be undone: ask the user, then call again with confirm=true.")


def register(mcp: FastMCP, dw: Dawarich) -> None:  # noqa: C901 - a flat list of small tools
    # ---------- overview ----------
    @mcp.tool(annotations=READ)
    def get_stats() -> Any:
        """Lifetime and per-year totals: distance, countries, cities, points."""
        return dw.get("/stats")

    @mcp.tool(annotations=READ)
    def get_timeline(start_at: str, end_at: str, distance_unit: str = "km") -> Any:
        """Day-by-day timeline (visits and journeys) between two ISO dates or date-times, e.g. 2026-11-01 and 2026-11-07."""
        return dw.get("/timeline", start_at=start_at, end_at=end_at, distance_unit=distance_unit)

    @mcp.tool(annotations=READ)
    def get_insights(year: int | None = None, details: bool = False, distance_unit: str = "km") -> Any:
        """Insights for a year (default: current). details=true adds comparisons and travel patterns."""
        return dw.get("/insights/details" if details else "/insights", year=year, distance_unit=distance_unit)

    @mcp.tool(annotations=READ)
    def visited_countries(start_at: str, end_at: str) -> Any:
        """Countries visited between two ISO date-times."""
        return dw.get("/countries/visited", start_at=start_at, end_at=end_at)

    @mcp.tool(annotations=READ)
    def visited_cities(start_at: str, end_at: str) -> Any:
        """Cities visited between two dates (YYYY-MM-DD)."""
        return dw.get("/countries/visited_cities", start_at=start_at, end_at=end_at)

    @mcp.tool(annotations=READ)
    def search_location_history(lat: float, lon: float, date_from: str | None = None, date_to: str | None = None,
                                limit: int = 50, radius_m: int | None = None) -> Any:
        """When was I near these coordinates? Optional date range and radius in metres."""
        return dw.get("/locations", lat=lat, lon=lon, date_from=date_from, date_to=date_to,
                      limit=limit, radius_override=radius_m)

    @mcp.tool(annotations=READ)
    def search_place_names(query: str) -> Any:
        """Find coordinates for a place name or address (for use in create_place, create_visit, create_note)."""
        return dw.get("/locations/suggestions", q=query)

    @mcp.tool(annotations=READ)
    def list_photos(start_date: str, end_date: str) -> Any:
        """Photos (from Immich) taken between two dates, with where they were taken."""
        return dw.get("/photos", start_date=start_date, end_date=end_date)

    @mcp.tool(annotations=READ)
    def list_tracks(start_at: str | None = None, end_at: str | None = None, page: int = 1, per_page: int = 50) -> Any:
        """Recorded tracks (journeys) as GeoJSON, newest first."""
        return dw.get("/tracks", start_at=start_at, end_at=end_at, page=page, per_page=per_page)

    # ---------- points ----------
    @mcp.tool(annotations=READ)
    def list_points(start_at: str, end_at: str, page: int = 1, per_page: int = 100, order: str = "asc") -> Any:
        """Raw GPS points between two ISO date-times (paged; keep ranges short)."""
        return dw.get("/points", start_at=start_at, end_at=end_at, page=page, per_page=min(per_page, 1000), order=order)

    @mcp.tool(annotations=WRITE)
    def add_points(points: list[dict[str, Any]]) -> Any:
        """Add GPS points, e.g. to fill a gap. Each item: {latitude, longitude, timestamp (ISO or unix), altitude?, speed?}."""
        locs = []
        for p in points:
            try:
                lat, lon, ts = float(p["latitude"]), float(p["longitude"]), p["timestamp"]
            except (KeyError, TypeError, ValueError):
                raise DawarichError("Each point needs latitude, longitude and timestamp.") from None
            props = _drop_none({"timestamp": ts, "altitude": p.get("altitude"), "speed": p.get("speed"),
                                "horizontal_accuracy": p.get("accuracy"), "device_id": "claude"})
            locs.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon, lat]},
                         "properties": props})
        if not locs:
            raise DawarichError("No points given.")
        return dw.request("POST", "/points", json={"locations": locs})

    @mcp.tool(annotations=WRITE)
    def move_point(point_id: int, latitude: float, longitude: float) -> Any:
        """Correct the position of one GPS point."""
        return dw.request("PATCH", f"/points/{point_id}", json={"point": {"latitude": latitude, "longitude": longitude}})

    @mcp.tool(annotations=DELETE)
    def delete_point(point_id: int, confirm: bool = False) -> Any:
        """Delete one GPS point. Ask the user first; pass confirm=true."""
        _confirm(confirm, "Deleting a point")
        return dw.request("DELETE", f"/points/{point_id}")

    # ---------- places ----------
    @mcp.tool(annotations=READ)
    def list_places(filter: str | None = None) -> Any:
        """Saved places (home, work, favourite spots)."""
        return dw.get("/places", filter=filter)

    @mcp.tool(annotations=WRITE)
    def create_place(name: str, latitude: float, longitude: float, visit_radius_m: int = 50) -> Any:
        """Save a named place."""
        return dw.request("POST", "/places", json={"name": name, "latitude": latitude, "longitude": longitude,
                                                    "visit_radius": visit_radius_m, "source": "manual"})

    @mcp.tool(annotations=WRITE)
    def update_place(place_id: int, name: str | None = None, latitude: float | None = None,
                     longitude: float | None = None, visit_radius_m: int | None = None,
                     archived: bool | None = None) -> Any:
        """Rename, move or archive a saved place. Only the fields given change."""
        body = _drop_none({"name": name, "latitude": latitude, "longitude": longitude,
                           "visit_radius": visit_radius_m, "archived": archived})
        return dw.request("PATCH", f"/places/{place_id}", json=body)

    @mcp.tool(annotations=DELETE)
    def delete_place(place_id: int, confirm: bool = False) -> Any:
        """Delete a saved place. Ask the user first; pass confirm=true."""
        _confirm(confirm, "Deleting a place")
        return dw.request("DELETE", f"/places/{place_id}")

    # ---------- visits ----------
    @mcp.tool(annotations=READ)
    def list_visits(start_at: str, end_at: str) -> Any:
        """Visits (stays at a place) between two ISO date-times."""
        return dw.get("/visits", start_at=start_at, end_at=end_at)

    @mcp.tool(annotations=WRITE)
    def create_visit(name: str, latitude: float, longitude: float, started_at: str, ended_at: str,
                     city: str | None = None, country: str | None = None) -> Any:
        """Record a visit (e.g. a hotel stay or a restaurant) with ISO start and end times."""
        visit: dict[str, Any] = {"name": name, "latitude": latitude, "longitude": longitude,
                                 "started_at": started_at, "ended_at": ended_at}
        addr = _drop_none({"city": city, "country": country})
        if addr:
            visit["address"] = addr
        return dw.request("POST", "/visits", json={"visit": visit})

    @mcp.tool(annotations=WRITE)
    def update_visit(visit_id: int, name: str | None = None, place_id: int | None = None,
                     status: str | None = None) -> Any:
        """Rename a visit, link it to a saved place, or set status to suggested, confirmed or declined."""
        if status is not None and status not in ("suggested", "confirmed", "declined"):
            raise DawarichError("status must be suggested, confirmed or declined")
        return dw.request("PATCH", f"/visits/{visit_id}",
                          json={"visit": _drop_none({"name": name, "place_id": place_id, "status": status})})

    @mcp.tool(annotations=DELETE)
    def delete_visit(visit_id: int, confirm: bool = False) -> Any:
        """Delete a visit. Ask the user first; pass confirm=true."""
        _confirm(confirm, "Deleting a visit")
        return dw.request("DELETE", f"/visits/{visit_id}")

    # ---------- notes ----------
    @mcp.tool(annotations=READ)
    def list_notes(start_at: str | None = None, end_at: str | None = None, trip_id: int | None = None,
                   page: int = 1, per_page: int = 50) -> Any:
        """Notes, optionally for a date range or for one trip."""
        return dw.get("/notes", start_at=start_at, end_at=end_at, page=page, per_page=per_page,
                      attachable_type="Trip" if trip_id else None, attachable_id=trip_id)

    @mcp.tool(annotations=WRITE)
    def create_note(noted_at: str, body: str, title: str | None = None, latitude: float | None = None,
                    longitude: float | None = None, trip_id: int | None = None) -> Any:
        """Write a note for a moment (ISO date-time), optionally at a location and attached to a trip
        (trip_id is the number in the trip's web address)."""
        note = _drop_none({"noted_at": noted_at, "body": body, "title": title, "latitude": latitude,
                           "longitude": longitude})
        if trip_id:
            note.update(attachable_type="Trip", attachable_id=trip_id)
        return dw.request("POST", "/notes", json={"note": note})

    @mcp.tool(annotations=WRITE)
    def update_note(note_id: int, body: str | None = None, title: str | None = None, noted_at: str | None = None,
                    latitude: float | None = None, longitude: float | None = None) -> Any:
        """Change a note. Only the fields given change."""
        return dw.request("PATCH", f"/notes/{note_id}", json={"note": _drop_none(
            {"body": body, "title": title, "noted_at": noted_at, "latitude": latitude, "longitude": longitude})})

    @mcp.tool(annotations=DELETE)
    def delete_note(note_id: int, confirm: bool = False) -> Any:
        """Delete a note. Ask the user first; pass confirm=true."""
        _confirm(confirm, "Deleting a note")
        return dw.request("DELETE", f"/notes/{note_id}")

    # ---------- trips (need a Dawarich version with /api/v1/trips) ----------
    def _trips() -> None:
        if not dw.trips_supported():
            raise DawarichError(TRIPS_MISSING)

    @mcp.tool(annotations=READ)
    def list_trips(start_at: str | None = None, end_at: str | None = None) -> Any:
        """Trips, optionally overlapping a date range."""
        _trips()
        return dw.get("/trips", start_at=start_at, end_at=end_at)

    @mcp.tool(annotations=READ)
    def get_trip(trip_id: int) -> Any:
        """One trip with its route."""
        _trips()
        return dw.get(f"/trips/{trip_id}")

    @mcp.tool(annotations=WRITE)
    def create_trip(name: str, started_at: str, ended_at: str, description: str | None = None) -> Any:
        """Create a trip from a start and end (ISO date-times). Dawarich fills in the route from recorded points,
        and photos from Immich appear on it automatically."""
        _trips()
        return dw.request("POST", "/trips", json={"trip": _drop_none(
            {"name": name, "started_at": started_at, "ended_at": ended_at, "description": description})})

    @mcp.tool(annotations=WRITE)
    def update_trip(trip_id: int, name: str | None = None, started_at: str | None = None,
                    ended_at: str | None = None, description: str | None = None) -> Any:
        """Change a trip. Only the fields given change."""
        _trips()
        return dw.request("PATCH", f"/trips/{trip_id}", json={"trip": _drop_none(
            {"name": name, "started_at": started_at, "ended_at": ended_at, "description": description})})

    @mcp.tool(annotations=DELETE)
    def delete_trip(trip_id: int, confirm: bool = False) -> Any:
        """Delete a trip (its points stay). Ask the user first; pass confirm=true."""
        _trips()
        _confirm(confirm, "Deleting a trip")
        return dw.request("DELETE", f"/trips/{trip_id}")
