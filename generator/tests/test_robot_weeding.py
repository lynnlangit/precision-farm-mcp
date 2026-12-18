"""The weeding robot's log: one corn field, one season, in place of that
field's broadcast herbicide pass. Farm 1B's robot logs hectares and liters;
Farm 1A's logs acres and quarts; the passes themselves are the same."""

import csv

import pytest

from farm_data_gen.cli import generate
from farm_data_gen.config import SimConfig
from farm_data_gen.robot_weeding import ACRES_PER_HECTARE, QUARTS_PER_LITER, ROBOT_NAME


@pytest.fixture(scope="module")
def farms(tmp_path_factory):
    out = {}
    for clean in (False, True):
        out_dir = tmp_path_factory.mktemp("clean" if clean else "messy")
        config = SimConfig(random_seed=42, num_fields=12, num_seasons=10, clean_records=clean)
        out[clean] = (out_dir, generate(config, out_dir))
    return out


def _rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def test_robot_ran_one_corn_field_in_the_newest_season(farms):
    out_dir, gt = farms[False]
    robot = gt["weeding_robot"]
    assert (robot["robot"], robot["field_name"], robot["season"], robot["crop"]) == (
        ROBOT_NAME, "West 120", 2025, "corn"
    )
    assert [p.name for p in (out_dir / "robot_weeding").iterdir()] == ["robot_passes_2025.csv"]
    rows = _rows(out_dir / "robot_weeding" / "robot_passes_2025.csv")
    assert [int(r["pass_number"]) for r in rows] == [1, 2, 3]
    assert all(r["field_name"] == "West 120" for r in rows)
    for r in rows:
        assert int(r["weeds_removed_blade"]) + int(r["weeds_spot_sprayed"]) == int(r["weeds_detected"])
    # Spot spraying covers a small share of the field.
    assert 0.05 < robot["acres_sprayed"] / robot["acres"] < 0.3


def test_robot_replaces_only_that_fields_broadcast_herbicide(farms):
    out_dir, _ = farms[False]
    rows = _rows(out_dir / "as_applied" / "as_applied_2025.csv")
    herbicide = {r["field_name"] for r in rows if "Herbicide" in r["product"]}
    fields = {r["field_name"] for r in rows}
    assert herbicide == fields - {"West 120"}
    for season in (2022, 2023, 2024):
        rows = _rows(out_dir / "as_applied" / f"as_applied_{season}.csv")
        assert any(r["field_name"] == "West 120" and "Herbicide" in r["product"] for r in rows)


def test_farm_2_logs_metric_units_farm_1_logs_acres_and_quarts(farms):
    (messy_dir, messy), (clean_dir, clean) = farms[False], farms[True]
    m = _rows(messy_dir / "robot_weeding" / "robot_passes_2025.csv")
    c = _rows(clean_dir / "robot_weeding" / "robot_passes_2025.csv")
    assert {(r["area_unit"], r["herbicide_unit"]) for r in m} == {("ha", "L")}
    assert {(r["area_unit"], r["herbicide_unit"]) for r in c} == {("ac", "qt")}
    for mr, cr in zip(m, c):
        assert mr["weeds_detected"] == cr["weeds_detected"]
        assert float(mr["herbicide_used"]) * QUARTS_PER_LITER == pytest.approx(
            float(cr["herbicide_used"]), abs=0.02
        )
        assert float(mr["area_sprayed"]) * ACRES_PER_HECTARE == pytest.approx(
            float(cr["area_sprayed"]), abs=0.02
        )
    assert messy["weeding_robot"] == clean["weeding_robot"]
    assert "DEF-ROBOTUNITS-2025" in {d["defect_id"] for d in messy["defects"]}
    assert "robot_metric_units" not in {d["type"] for d in clean["defects"]}


def test_short_run_without_the_robot_season_still_generates(tmp_path):
    config = SimConfig(random_seed=7, num_fields=10, num_seasons=6)
    gt = generate(config, tmp_path)
    assert gt["weeding_robot"] is None or gt["weeding_robot"]["crop"] == "corn"
