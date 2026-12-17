"""The farm map the grower web app draws next to an answer: every field's
outline for one season, the asked-about field's yield-monitor readings
averaged into a coarse grid, and that field's profit per acre season by
season.

Drawn by code from the records, never by the AI: nothing here is shown to
the narrator, and nothing an answer depends on is computed here. Outlines
are the boundary files' bounding boxes, already normalized to lon/lat on
ingest whatever CRS the season's file declared (see ingest_boundaries and
crs.py), so a season exported in UTM lines up with one exported in lon/lat.
The synthetic farm's fields are rectangles, so a box is the field; a real
farm's irregular outlines would need the full geometry kept on ingest.
"""

from __future__ import annotations

from typing import Any

from .pipeline import FarmSnapshot
from .records_behind import UnknownField, _names_by_season
from .season_story import add_season_story

GRID_ROWS = 6
GRID_COLS = 6
# A grid cell with fewer readings than this is left blank ("too few
# readings") rather than coloured from one or two points.
CELL_MIN_POINTS = 3


def _outlines(snap: FarmSnapshot, season: int) -> list[dict[str, Any]]:
    rows = snap.con.execute(
        "SELECT field_name, acres, crop, min_lon, max_lon, min_lat, max_lat, source_crs "
        "FROM boundary_fields WHERE season = ? ORDER BY field_name",
        [season],
    ).fetchall()
    return [
        {
            "name": name,
            "acres": acres,
            "crop": crop,
            "min_lon": min_lon,
            "max_lon": max_lon,
            "min_lat": min_lat,
            "max_lat": max_lat,
            "source_crs": crs,
        }
        for name, acres, crop, min_lon, max_lon, min_lat, max_lat, crs in rows
    ]


def _yield_grid(
    snap: FarmSnapshot, names: set[str], season: int, box: dict[str, Any]
) -> dict[str, Any] | None:
    """The field's yield-monitor readings for the season, averaged per grid
    cell (dry bu/ac). None when the monitor recorded nothing."""
    if not names:
        return None
    points = snap.con.execute(
        f"SELECT lon, lat, dry_bu_ac FROM yield_monitor_points WHERE season = ? "
        f"AND field_name IN ({', '.join('?' * len(names))})",
        [season, *sorted(names)],
    ).fetchall()
    if not points:
        return None
    width = box["max_lon"] - box["min_lon"]
    height = box["max_lat"] - box["min_lat"]
    sums = [[0.0] * GRID_COLS for _ in range(GRID_ROWS)]
    counts = [[0] * GRID_COLS for _ in range(GRID_ROWS)]
    outside = 0
    for lon, lat, bu in points:
        fx = (lon - box["min_lon"]) / width if width else -1
        fy = (box["max_lat"] - lat) / height if height else -1  # row 0 = north edge
        if not (0 <= fx <= 1 and 0 <= fy <= 1):
            outside += 1
            continue
        col = min(GRID_COLS - 1, int(fx * GRID_COLS))
        row = min(GRID_ROWS - 1, int(fy * GRID_ROWS))
        sums[row][col] += bu
        counts[row][col] += 1
    cells = [
        [
            round(sums[r][c] / counts[r][c], 1) if counts[r][c] >= CELL_MIN_POINTS else None
            for c in range(GRID_COLS)
        ]
        for r in range(GRID_ROWS)
    ]
    values = [v for row in cells for v in row if v is not None]
    return {
        "rows": GRID_ROWS,
        "cols": GRID_COLS,
        "cells": cells,
        "point_count": len(points),
        "points_outside": outside,
        "empty_cells": sum(1 for row in cells for v in row if v is None),
        "min": min(values) if values else None,
        "max": max(values) if values else None,
    }


def field_map(
    snap: FarmSnapshot, field_name: str | None = None, season: int | None = None
) -> dict[str, Any]:
    """{"season", "fields": [...], "selected": {...} | None}.

    With no field, the whole farm in `season` (default: the latest season).
    With a field (any spelling the records used), that field is selected:
    the map shows `season`, or the field's latest season when none is
    given, plus its yield grid for that season and its profit per acre in
    every season it was farmed. Raises UnknownField for a name no record uses.
    """
    selected = None
    if field_name is not None:
        canonical_id = snap.canonical_id_for_name(field_name)
        if canonical_id is None:
            raise UnknownField(f"no field named {field_name!r} in these records")
        lineage = snap.identity.lineages[canonical_id]
        active = sorted(lineage.display_name_by_season)
        if season is None or season not in lineage.display_name_by_season:
            # A season the field wasn't farmed (before a split, after a lease
            # ended): show the nearest one it was, not an empty map.
            target = season if season is not None else active[-1]
            season = min(active, key=lambda s: (abs(s - target), -s))
        display = lineage.display_name_by_season[season]
        seasons = [
            {
                "season": s,
                "crop": rec.crop,
                "profit": rec.profit,
                "profit_per_acre": rec.profit_per_acre,
                "lost_money": rec.profit < 0,
            }
            for (cid, s), rec in sorted(snap.profit_records.items(), key=lambda kv: kv[0][1])
            if cid == canonical_id
        ]
        # Yield, rain, nitrogen and the robot beside each season's profit,
        # for the web app's season story chart (farm_core.season_story).
        story = add_season_story(snap, canonical_id, seasons)
        selected = {
            "name": display,
            "season": season,
            "seasons": seasons,
            "yield": None,
            **story,
        }
    elif season is None:
        season = snap.seasons[-1]

    fields = _outlines(snap, season)
    if selected is not None:
        box = next((f for f in fields if f["name"] == selected["name"]), None)
        if box is not None:
            names = _names_by_season(snap, selected["name"]).get(season, set())
            selected["yield"] = _yield_grid(snap, names, season, box)
            selected["crop"] = box["crop"]
            selected["acres"] = box["acres"]
    return {"season": season, "fields": fields, "selected": selected}
