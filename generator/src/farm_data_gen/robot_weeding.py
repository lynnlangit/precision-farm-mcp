"""Weeding robot log: one corn field, one season, run by a small autonomous
weeding robot (the "Prairie Hoe", a made-up name) instead of the broadcast
sprayer. Inspired by real camera-guided weeding robots: a camera finds each
weed, a blade pulls most of them, and the rest get a spot of herbicide, so
only a small share of the field's acres is ever sprayed.

The robot keeps its own log, separate from the sprayer's as-applied log --
one CSV per season, one row per pass over the field. That is the teaching
point: a new machine brings a new record that has to be joined with the
others before "did the robot cut my herbicide use?" can be answered.

On the messy farm (Farm 1B) the robot's export is in its maker's own units,
hectares and liters, the way a closed system often logs; Farm 1A's clean
records log acres and quarts. Either way the farm history is the same: the
messy log is just the same passes written in other units.
"""

from __future__ import annotations

import csv
import dataclasses
import datetime
import io

from . import rng as rng_mod
from .farm import FarmModel
from .field_identity import CORN

ROBOT_NAME = "Prairie Hoe"
ROBOT_FIELD_ID = "root_01"  # West 120: continuous corn, so earlier years compare like for like
HERBICIDE_PRODUCT = "Glyphosate + Residual Herbicide"

# Unit conversions (must match farm_core.field_conditions).
ACRES_PER_HECTARE = 2.47105
QUARTS_PER_LITER = 1.05669

_HEADER = [
    "pass_date",
    "field_name",
    "robot",
    "pass_number",
    "area_covered",
    "area_sprayed",
    "area_unit",
    "weeds_detected",
    "weeds_removed_blade",
    "weeds_spot_sprayed",
    "herbicide_product",
    "herbicide_used",
    "herbicide_unit",
]


@dataclasses.dataclass(frozen=True)
class RobotTarget:
    field_id: str
    season: int


def robot_target(farm: FarmModel) -> RobotTarget | None:
    """The one field and season the robot ran, or None when this farm's
    shape (a short --seasons run, a field not planted to corn) has no place
    for it."""
    config = farm.config
    seasons = config.seasons
    season = seasons[min(config.robot_season_index, len(seasons) - 1)]
    as_applied_seasons = seasons[-config.as_applied_seasons_count :]
    if season not in as_applied_seasons:
        return None
    if ROBOT_FIELD_ID not in farm.fields_active_in(season):
        return None
    if farm.record(ROBOT_FIELD_ID, season).crop != CORN:
        return None
    return RobotTarget(ROBOT_FIELD_ID, season)


def build_robot_weeding_files(farm: FarmModel) -> tuple[dict[int, tuple[str, str]], list[dict]]:
    """({season: (filename, csv_text)}, defect records)."""
    config = farm.config
    target = robot_target(farm)
    if target is None:
        return {}, []

    field_id, season = target.field_id, target.season
    name = farm.display_name(field_id, season)
    acres = farm.acres_by_field[field_id]
    metric = not config.clean_records
    r = rng_mod.derive_rng(config.random_seed, field_id, "robot_weeding", season)

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(_HEADER)

    weeds_per_acre = float(r.uniform(*config.robot_weeds_per_acre_first_pass_range))
    spray_rate = float(r.uniform(*config.robot_spray_rate_qt_ac_range))
    first_day = int(r.integers(5, 12))
    for i in range(config.robot_passes):
        pass_date = datetime.date(season, 6, first_day) + datetime.timedelta(days=14 * i)
        weeds = int(round(weeds_per_acre * acres))
        blade = int(round(weeds * float(r.uniform(*config.robot_blade_share_range))))
        sprayed_acres = acres * float(r.uniform(*config.robot_sprayed_fraction_range))
        quarts = sprayed_acres * spray_rate
        if metric:
            covered, sprayed, area_unit = acres / ACRES_PER_HECTARE, sprayed_acres / ACRES_PER_HECTARE, "ha"
            used, used_unit = quarts / QUARTS_PER_LITER, "L"
        else:
            covered, sprayed, area_unit = acres, sprayed_acres, "ac"
            used, used_unit = quarts, "qt"
        writer.writerow(
            [
                pass_date.isoformat(),
                name,
                ROBOT_NAME,
                i + 1,
                round(covered, 1),
                round(sprayed, 2),
                area_unit,
                weeds,
                blade,
                weeds - blade,
                HERBICIDE_PRODUCT,
                round(used, 2),
                used_unit,
            ]
        )
        weeds_per_acre *= float(r.uniform(*config.robot_weed_decline_range))

    files = {season: (f"robot_passes_{season}.csv", buf.getvalue())}
    defects: list[dict] = []
    if metric:
        defects.append(
            {
                "defect_id": f"DEF-ROBOTUNITS-{season}",
                "type": "robot_metric_units",
                "field_id": field_id,
                "season": season,
                "detail": (
                    f"The {ROBOT_NAME} weeding robot logs area in hectares and herbicide in "
                    "liters, while the sprayer's as-applied log uses acres and qt/ac."
                ),
                "expected_detection": (
                    "Comparing the robot year's herbicide with sprayer years must convert "
                    "liters to quarts and hectares to acres first."
                ),
                "ground_truth_correction": (
                    f"1 ha = {ACRES_PER_HECTARE} ac; 1 L = {QUARTS_PER_LITER} qt."
                ),
            }
        )
    return files, defects


def robot_ground_truth(farm: FarmModel, files: dict[int, tuple[str, str]]) -> dict | None:
    """What the robot did, in acres and quarts, from the CSV as written (so
    the answer key uses the same rounded numbers the pipeline reads)."""
    target = robot_target(farm)
    if target is None or target.season not in files:
        return None
    rows = list(csv.DictReader(io.StringIO(files[target.season][1])))
    to_ac = ACRES_PER_HECTARE if rows[0]["area_unit"] == "ha" else 1.0
    to_qt = QUARTS_PER_LITER if rows[0]["herbicide_unit"] == "L" else 1.0
    acres = farm.acres_by_field[target.field_id]
    sprayed = sum(float(r["area_sprayed"]) for r in rows) * to_ac
    quarts = sum(float(r["herbicide_used"]) for r in rows) * to_qt
    return {
        "robot": ROBOT_NAME,
        "field_id": target.field_id,
        "field_name": farm.display_name(target.field_id, target.season),
        "season": target.season,
        "crop": farm.record(target.field_id, target.season).crop,
        "passes": len(rows),
        "acres": acres,
        "acres_sprayed": round(sprayed, 1),
        "herbicide_qt": round(quarts, 1),
        "herbicide_qt_ac": round(quarts / acres, 2),
        "weeds_removed_blade": sum(int(r["weeds_removed_blade"]) for r in rows),
        "weeds_spot_sprayed": sum(int(r["weeds_spot_sprayed"]) for r in rows),
    }
