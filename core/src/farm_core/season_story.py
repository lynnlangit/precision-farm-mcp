"""What the web app's season story chart is drawn from: one field, every
season it was farmed, and next to each season's profit the other records
for that season -- yield, rain, nitrogen, and the weeding robot where it ran.

Drawn by code from the records, never by the AI, and never seen by the
narrator (it rides along on field_map's selected field). Nothing here says
*why* a season went the way it did: these are the records side by side.

- Yield: net bushels from the scale tickets over the field's acres, the
  same bushels the profit is computed from (never the yield monitor).
- Rain: the farm's weather record, the same total for every field.
- Nitrogen: the as-applied log in lb N/ac, UAN gallons converted as in
  field_conditions; None for a season before the logs start.
- Robot: passes and herbicide qt/ac from the robot's own log, or None.
"""

from __future__ import annotations

from typing import Any

from .field_conditions import (
    LookupRefused,
    _input_kind,
    _logged_seasons,
    _nitrogen_entry,
    _season_weather_totals,
    robot_season,
)
from .pipeline import FarmSnapshot

MM_PER_INCH = 25.4


def _yield_bu_ac(snap: FarmSnapshot, name: str, season: int, acres: float) -> float | None:
    row = snap.con.execute(
        "SELECT SUM(net_bushels) FROM scale_ticket_loads WHERE field_name = ? AND season = ?",
        [name, season],
    ).fetchone()
    if not row or row[0] is None or not acres:
        return None
    return round(float(row[0]) / acres, 1)


def _nitrogen_lb_n_ac(snap: FarmSnapshot, name: str, season: int) -> float | None:
    """Every nitrogen pass that season, added up, in lb N/ac."""
    total, found = 0.0, False
    for product, rate, unit in snap.con.execute(
        "SELECT product, rate, rate_unit FROM as_applied_events "
        "WHERE field_name = ? AND season = ? ORDER BY timestamp",
        [name, season],
    ).fetchall():
        if _input_kind(product) == "nitrogen":
            total += _nitrogen_entry(product, float(rate), unit)["rate"]
            found = True
    return round(total, 1) if found else None


def _robot(snap: FarmSnapshot, name: str, season: int) -> dict[str, Any] | None:
    try:
        robot = robot_season(snap, name, season)
    except LookupRefused:  # a log whose units can't be converted: leave it off
        return None
    if robot is None:
        return None
    return {
        "robot": robot["robot"],
        "passes": robot["passes"],
        "herbicide_qt_ac": robot["herbicide_qt_ac"],
    }


def add_season_story(snap: FarmSnapshot, canonical_id: str, seasons: list[dict]) -> dict[str, Any]:
    """Fill in yield, rain, nitrogen and robot on each of `seasons` (field_map's
    per-season profit rows for one field), in place. Returns what the chart
    says about the rows as a whole: when the nitrogen logs start, and whether
    any season has a robot row."""
    lineage = snap.identity.lineages[canonical_id]
    rain = _season_weather_totals(snap)
    logged = set(_logged_seasons(snap))
    for s in seasons:
        season = s["season"]
        rec = snap.profit_records[(canonical_id, season)]
        name = lineage.display_name_by_season[season]
        s["yield_bu_ac"] = _yield_bu_ac(snap, name, season, rec.acres)
        s["rain_in"] = round(rain[season][0] / MM_PER_INCH, 1) if season in rain else None
        s["nitrogen_lb_n_ac"] = _nitrogen_lb_n_ac(snap, name, season) if season in logged else None
        s["nitrogen_logged"] = season in logged
        s["robot"] = _robot(snap, name, season)
    return {
        "nitrogen_logs_start": min(logged) if logged else None,
        "has_robot": any(s["robot"] for s in seasons),
    }
