"""farm_core.field_map: what the web app's farm map is drawn from. Checked
against the raw boundary and yield-monitor files on disk."""

import csv
import json
from pathlib import Path

import pytest

from farm_core.field_map import CELL_MIN_POINTS, GRID_COLS, GRID_ROWS, field_map
from farm_core.records_behind import UnknownField

DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "synthetic"


def _boundary_names(season: int) -> set[str]:
    path = DATA_DIR / "boundaries" / f"field_boundaries_{season}.geojson"
    return {f["properties"]["field_name"] for f in json.loads(path.read_text())["features"]}


def test_whole_farm_is_the_latest_boundary_file(farm_snapshot):
    m = field_map(farm_snapshot)
    assert m["season"] == 2025 and m["selected"] is None
    assert {f["name"] for f in m["fields"]} == _boundary_names(2025)


def test_every_season_lines_up_whatever_crs_its_file_declares(farm_snapshot):
    """Seasons exported in UTM (EPSG:26914) land on the same lon/lat as the
    ones exported in lon/lat: a field that never changed keeps its box."""
    crs_seen = set()
    boxes = {}
    for season in farm_snapshot.seasons:
        for f in field_map(farm_snapshot, season=season)["fields"]:
            crs_seen.add(f["source_crs"])
            if f["name"] == "Marginal Eighty":
                boxes[season] = (f["min_lon"], f["max_lon"], f["min_lat"], f["max_lat"])
    assert crs_seen == {"EPSG:4326", "EPSG:26914"}  # the messy farm mixes both
    first = boxes[min(boxes)]
    for box in boxes.values():
        assert box == pytest.approx(first, abs=1e-5)
    assert all(-98 < b[0] < -97 and 47 < b[2] < 48 for b in boxes.values())


def test_a_field_selects_its_latest_season_and_every_seasons_profit(farm_snapshot):
    sel = field_map(farm_snapshot, "Marginal Eighty")["selected"]
    assert sel["name"] == "Marginal Eighty" and sel["season"] == 2025
    assert [s["season"] for s in sel["seasons"]] == list(range(2016, 2026))
    cid = farm_snapshot.canonical_id_for_name("Marginal Eighty")
    for s in sel["seasons"]:
        rec = farm_snapshot.profit_records[(cid, s["season"])]
        assert s["profit"] == rec.profit and s["lost_money"] == (rec.profit < 0)
        assert s["crop"] == rec.crop


def test_crops_rotate_and_continuous_corn_stays_corn(farm_snapshot):
    """The crop per season, from the boundary files: Marginal Eighty
    switches corn/soybean each year, West 120 is corn every year."""
    crops = [s["crop"] for s in field_map(farm_snapshot, "Marginal Eighty")["selected"]["seasons"]]
    assert set(crops) == {"corn", "soybean"}
    assert all(a != b for a, b in zip(crops, crops[1:]))
    west = field_map(farm_snapshot, "West 120")["selected"]["seasons"]
    assert {s["crop"] for s in west} == {"corn"}


def test_yield_grid_averages_the_monitor_file(farm_snapshot):
    sel = field_map(farm_snapshot, "Marginal Eighty", 2025)["selected"]
    grid = sel["yield"]
    with (DATA_DIR / "yield_monitor" / "yield_monitor_marginal_eighty_2025.csv").open() as f:
        values = [float(r["dry_bu_ac"]) for r in csv.DictReader(f)]
    assert grid["point_count"] == len(values)
    assert len(grid["cells"]) == GRID_ROWS and all(len(r) == GRID_COLS for r in grid["cells"])
    filled = [v for row in grid["cells"] for v in row if v is not None]
    assert min(values) <= grid["min"] <= grid["max"] <= max(values)
    assert len(filled) + grid["empty_cells"] == GRID_ROWS * GRID_COLS
    assert CELL_MIN_POINTS >= 2  # one stray reading never colours a square


def test_a_season_the_field_was_not_farmed_shows_the_nearest_one(farm_snapshot):
    # South 160 South only exists after the split.
    sel = field_map(farm_snapshot, "South 160 South", 2016)["selected"]
    assert sel["season"] > 2016 and sel["season"] == min(s["season"] for s in sel["seasons"])
    assert "South 160 South" in {f["name"] for f in field_map(farm_snapshot, season=sel["season"])["fields"]}


def test_any_spelling_the_records_used_finds_the_field(farm_snapshot):
    assert field_map(farm_snapshot, "marginal eighty")["selected"]["name"] == "Marginal Eighty"


def test_unknown_field_is_refused(farm_snapshot):
    with pytest.raises(UnknownField):
        field_map(farm_snapshot, "Imaginary Quarter")


# --- the season story's rows (farm_core.season_story) -----------------------


def test_story_rows_come_from_scale_tickets_weather_and_the_as_applied_log(farm_snapshot):
    """Yield is the scale tickets' bushels over the field's acres (what profit
    is computed from), rain is the farm's weather total for the season, and
    nitrogen is the as-applied log, which starts in 2022."""
    sel = field_map(farm_snapshot, "East 80")["selected"]
    assert sel["nitrogen_logs_start"] == 2022 and sel["has_robot"] is False
    cid = farm_snapshot.canonical_id_for_name("East 80")
    con = farm_snapshot.con
    for s in sel["seasons"]:
        rec = farm_snapshot.profit_records[(cid, s["season"])]
        bushels = con.execute(
            "SELECT SUM(net_bushels) FROM scale_ticket_loads WHERE field_name = ? AND season = ?",
            [rec.display_name, s["season"]],
        ).fetchone()[0]
        assert s["yield_bu_ac"] == round(bushels / rec.acres, 1)
        mm = con.execute(
            "SELECT SUM(precip_mm) FROM weather_daily WHERE season = ?", [s["season"]]
        ).fetchone()[0]
        assert s["rain_in"] == round(mm / 25.4, 1)
        assert s["nitrogen_logged"] == (s["season"] >= 2022)
        if s["season"] < 2022:
            assert s["nitrogen_lb_n_ac"] is None
        assert s["robot"] is None
    corn_n = [s["nitrogen_lb_n_ac"] for s in sel["seasons"] if s["crop"] == "corn" and s["nitrogen_logged"]]
    assert corn_n and all(n > 100 for n in corn_n)


def test_story_has_a_robot_row_only_where_the_robot_ran(farm_snapshot):
    sel = field_map(farm_snapshot, "West 120")["selected"]
    assert sel["has_robot"] is True
    robot = {s["season"]: s["robot"] for s in sel["seasons"] if s["robot"]}
    assert set(robot) == {2025}
    assert robot[2025]["passes"] == 3 and robot[2025]["robot"] == "Prairie Hoe"
    assert robot[2025]["herbicide_qt_ac"] == 0.55
