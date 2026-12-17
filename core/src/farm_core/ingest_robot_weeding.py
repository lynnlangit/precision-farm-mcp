"""Ingest the weeding robot's own log, one file per season
(robot_weeding/robot_passes_YYYY.csv), one row per pass over a field.

The robot keeps this log itself, apart from the sprayer's as-applied log,
and may write it in its maker's units (hectares and liters). Rows are kept
exactly as logged; farm_core.field_conditions converts units when it
compares the robot's herbicide with the sprayer's. A farm with no robot has
no folder, and that is not an error.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

import duckdb

from . import db as db_mod

_FILENAME_RE = re.compile(r"robot_passes_(\d{4})\.csv$")


def ingest_robot_weeding(con: duckdb.DuckDBPyConnection, data_dir: Path) -> int:
    total = 0
    for path in sorted((data_dir / "robot_weeding").glob("robot_passes_*.csv")):
        match = _FILENAME_RE.match(path.name)
        if not match:
            raise ValueError(f"Unrecognized robot log filename: {path.name}")
        season = int(match.group(1))

        with path.open(encoding="utf-8", newline="") as f:
            rows = [
                {
                    "season": season,
                    "field_name": r["field_name"],
                    "pass_date": r["pass_date"],
                    "robot": r["robot"],
                    "pass_number": int(r["pass_number"]),
                    "area_covered": float(r["area_covered"]),
                    "area_sprayed": float(r["area_sprayed"]),
                    "area_unit": r["area_unit"],
                    "weeds_detected": int(r["weeds_detected"]),
                    "weeds_removed_blade": int(r["weeds_removed_blade"]),
                    "weeds_spot_sprayed": int(r["weeds_spot_sprayed"]),
                    "herbicide_product": r["herbicide_product"],
                    "herbicide_used": float(r["herbicide_used"]),
                    "herbicide_unit": r["herbicide_unit"],
                    "source_file": path.name,
                }
                for r in csv.DictReader(f)
            ]
        db_mod.replace_rows(con, "robot_passes", path.name, rows)
        total += len(rows)
    return total
