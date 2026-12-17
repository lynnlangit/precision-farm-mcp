"""MCP server: as-applied input logs (last four seasons only) and the
weeding robot's herbicide. Thin transport wrapper around the
as_applied_events and robot_passes tables -- absence of data for
older seasons is expected and returned as an empty, non-error result.
"""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import BaseModel

from farm_core import field_conditions
from farm_core.server_support import (
    SnapshotProvenance,
    audit_log as _audit_log,
    confirmation_guarded as _confirmation_guarded,
    provenance as _provenance,
    snapshot as _snapshot,
)

mcp = FastMCP("as-applied")


# Tool functions build one of these, then return its .model_dump() -- see
# mcp_report_export.server for why (a bare Pydantic return type makes
# FastMCP's client-side schema validation reject the refusal shape; a Union
# return type wraps every response in a {"result": ...} envelope). Real
# enforcement happens at construction time, not via the advertised MCP schema.
class AsAppliedEvent(BaseModel):
    timestamp: str
    product: str
    rate: float
    rate_unit: str
    lat: float
    lon: float


class GetAsAppliedEventsResult(BaseModel):
    events: list[AsAppliedEvent]
    provenance: SnapshotProvenance
    modeled: dict[str, Any] | None = None

class AppliedInput(BaseModel):
    input: str
    product: str
    rate: float
    unit: str
    as_logged_rate: float
    as_logged_unit: str
    converted: bool


class GetAppliedInputsResult(BaseModel):
    field_name: str
    asked_name: str
    season: int
    crop: str | None
    logged: bool
    logged_seasons: list[int]
    applied_inputs: list[AppliedInput]
    nitrogen_lb_n_ac: float | None
    uan32_lb_n_per_gal: float
    provenance: SnapshotProvenance
    modeled: dict[str, Any] | None = None


class NitrogenSeason(BaseModel):
    season: int
    field_name: str
    crop: str | None
    product: str
    n_lb_n_ac: float
    as_logged_rate: float
    as_logged_unit: str
    converted: bool


class NitrogenCropRange(BaseModel):
    num_seasons: int
    min_lb_n_ac: float
    min_season: int
    max_lb_n_ac: float
    max_season: int
    spread_lb_n_ac: float


class GetNitrogenHistoryResult(BaseModel):
    field_name: str
    asked_name: str
    nitrogen_by_season: list[NitrogenSeason]
    nitrogen_by_crop: dict[str, NitrogenCropRange]
    logs_start_season: int
    uan32_lb_n_per_gal: float
    provenance: SnapshotProvenance
    modeled: dict[str, Any] | None = None


class HerbicideSeason(BaseModel):
    season: int
    field_name: str
    crop: str | None
    method: str  # "broadcast sprayer" | "weeding robot"
    herbicide_qt_ac: float
    # Only for a weeding robot season:
    robot: str | None = None
    passes: int | None = None
    sprayed_rate_qt_ac: float | None = None
    acres: float | None = None
    acres_sprayed: float | None = None
    pct_acres_sprayed: int | None = None
    weeds_removed_blade: int | None = None
    weeds_spot_sprayed: int | None = None
    converted: bool | None = None
    as_logged_herbicide: float | None = None
    as_logged_herbicide_unit: str | None = None
    as_logged_area_sprayed: float | None = None
    as_logged_area_unit: str | None = None


class HerbicideComparison(BaseModel):
    crop: str | None
    robot_season: int
    robot_qt_ac: float
    sprayer_seasons: list[int]
    num_sprayer_seasons: int
    sprayer_avg_qt_ac: float
    difference_qt_ac: float
    pct_difference: int | None
    robot_used: str  # "less" | "more" | "the same"


class GetHerbicideHistoryResult(BaseModel):
    field_name: str
    asked_name: str
    herbicide_by_season: list[HerbicideSeason]
    robot_seasons: list[int]
    robot: str | None
    comparison: HerbicideComparison | None
    logs_start_season: int
    provenance: SnapshotProvenance
    modeled: dict[str, Any] | None = None


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True))
@_confirmation_guarded
def get_as_applied_events(field_name: str, season: int) -> dict:
    """List as-applied input events (seed, N, P, K, chemical) for one
    field/season. As-applied logs only exist for the newest four seasons --
    an older season returns an empty list, not an error.

    Args:
        field_name: The stable boundary field name.
        season: The season year.

    Returns:
        {"events": [...], "provenance": {...}} on success (events may be
        empty), or {"error": "...", "code": "invalid_input"} for an
        unrecognized season.
    """
    snap = _snapshot()
    if season not in snap.seasons:
        return {
            "error": f"unknown season {season}; known seasons are {snap.seasons}",
            "code": "invalid_input",
        }

    rows = snap.con.execute(
        "SELECT timestamp, product, rate, rate_unit, lat, lon FROM as_applied_events "
        "WHERE field_name = ? AND season = ? ORDER BY timestamp",
        [field_name, season],
    ).fetchall()

    _audit_log().log(
        "tool_executed", tool="get_as_applied_events", field_name=field_name, season=season
    )
    events = [
        {
            "timestamp": str(r[0]),
            "product": r[1],
            "rate": r[2],
            "rate_unit": r[3],
            "lat": r[4],
            "lon": r[5],
        }
        for r in rows
    ]
    return GetAsAppliedEventsResult(
        events=events, provenance=SnapshotProvenance(**_provenance())
    ).model_dump()


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True))
@_confirmation_guarded
def get_applied_inputs(field_name: str, season: int) -> dict:
    """What the as-applied log shows for one field and season: seed, N, P,
    K and herbicide rates. Nitrogen is always reported in lb N/ac; a season
    logged in gal/ac of UAN 32% is converted (the as-logged reading is kept
    beside it). A season before the logs start returns logged=false and an
    empty list, not an error.

    Args:
        field_name: The field name, current or from a past season.
        season: The season year.

    Returns:
        {"applied_inputs": [...], "nitrogen_lb_n_ac": ..., "logged": ...,
        "provenance": {...}} on success, or {"error": "...", "code": ...}
        for an unknown season or field.
    """
    try:
        summary = field_conditions.applied_inputs(_snapshot(), field_name, season)
    except field_conditions.LookupRefused as e:
        return {"error": e.reason, "code": e.code}
    _audit_log().log(
        "tool_executed", tool="get_applied_inputs", field_name=field_name, season=season
    )
    return GetAppliedInputsResult(
        **summary, provenance=SnapshotProvenance(**_provenance())
    ).model_dump()


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True))
@_confirmation_guarded
def get_nitrogen_history(field_name: str) -> dict:
    """Nitrogen in lb N/ac for every logged season of one field, with the
    crop each season and the lowest/highest rate per crop (corn and soybean
    take very different N, so they are never compared with each other).

    Args:
        field_name: The field name, current or from a past season.

    Returns:
        {"nitrogen_by_season": [...], "nitrogen_by_crop": {...},
        "logs_start_season": ..., "provenance": {...}} on success, or
        {"error": "...", "code": "not_found"}.
    """
    try:
        summary = field_conditions.nitrogen_history(_snapshot(), field_name)
    except field_conditions.LookupRefused as e:
        return {"error": e.reason, "code": e.code}
    _audit_log().log("tool_executed", tool="get_nitrogen_history", field_name=field_name)
    return GetNitrogenHistoryResult(
        **summary, provenance=SnapshotProvenance(**_provenance())
    ).model_dump()


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True))
@_confirmation_guarded
def get_herbicide_history(field_name: str) -> dict:
    """Herbicide in qt/ac, averaged over the whole field, for every logged
    season of one field: the sprayer's broadcast pass, or the weeding
    robot's spot spraying (its own log, converted from hectares and liters
    when the robot logged those). When the robot ran, its season is
    compared with the sprayer seasons of the same crop. A field the robot
    never ran on returns its sprayer seasons and comparison=None.

    Args:
        field_name: The field name, current or from a past season.

    Returns:
        {"herbicide_by_season": [...], "robot_seasons": [...],
        "comparison": {...} | None, "logs_start_season": ...,
        "provenance": {...}} on success, or {"error": "...", "code": ...}.
    """
    try:
        summary = field_conditions.herbicide_history(_snapshot(), field_name)
    except field_conditions.LookupRefused as e:
        return {"error": e.reason, "code": e.code}
    _audit_log().log("tool_executed", tool="get_herbicide_history", field_name=field_name)
    result = GetHerbicideHistoryResult(
        **summary, provenance=SnapshotProvenance(**_provenance())
    ).model_dump()
    # A sprayer season has no robot figures: leave those keys out rather
    # than send the model a row of nulls.
    result["herbicide_by_season"] = [
        {k: v for k, v in row.items() if v is not None} for row in result["herbicide_by_season"]
    ]
    return result


if __name__ == "__main__":
    mcp.run()
