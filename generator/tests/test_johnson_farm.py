"""Farm 2, Johnson Farm: a different farm from the same generator."""

import json

import openpyxl
import pytest

from farm_data_gen.cli import generate
from farm_data_gen.profiles import JOHNSON_ROSTER, config_for


@pytest.fixture(scope="module")
def johnson(tmp_path_factory):
    out = tmp_path_factory.mktemp("johnson")
    truth = generate(config_for("johnson"), out)
    return out, truth


def _profit_per_acre(truth, field_id, season):
    return truth["profitability"][field_id][str(season)]["profit_per_acre"]


def test_its_own_fields_crops_and_seasons(johnson):
    _out, truth = johnson
    assert truth["generator"]["seasons"] == list(range(2018, 2026))
    assert truth["generator"]["farm"] == "johnson"
    names = {f["display_name_by_season"]["2025"] for f in truth["canonical_fields"].values()}
    assert names == {name for _fid, name, _role in JOHNSON_ROSTER}
    crops = {c for f in truth["canonical_fields"].values() for c in f["crop_by_season"].values()}
    assert crops == {"wheat", "canola", "soybean"}
    assert truth["identity_events"] == []  # no split, merge, rename or lost lease


def test_its_records_are_clean_and_it_has_no_robot(johnson):
    out, truth = johnson
    types = {d["type"] for d in truth["defects"]}
    # Only the farm's real history: the drought, the weak zone, and the
    # notes column every ledger tab has.
    assert types <= {"weather_shortfall", "bad_zone", "spreadsheet_notes_column"}
    assert not (out / "robot_weeding").exists()
    assert truth["catastrophic_year"] is None and truth["mgmtshortfall"] is None


def test_2021_drought_is_every_fields_worst_year(johnson):
    _out, truth = johnson
    assert truth["weathershortfall"]["season"] == 2021
    for field_id in truth["canonical_fields"]:
        by_season = {s: _profit_per_acre(truth, field_id, s) for s in range(2018, 2026)}
        assert min(by_season, key=by_season.get) == 2021, field_id


def test_pothole_half_loses_money_most_years(johnson):
    _out, truth = johnson
    marginal = truth["marginal_field_id"]
    assert truth["canonical_fields"][marginal]["display_name_by_season"]["2025"] == "Pothole Half"
    losses = sum(_profit_per_acre(truth, marginal, s) < 0 for s in range(2018, 2026))
    assert losses >= 6


def test_burlington_flats_has_a_weak_zone_in_a_profitable_year(johnson):
    _out, truth = johnson
    zone = truth["bad_zone"]
    assert truth["canonical_fields"][zone["field_id"]]["display_name_by_season"]["2025"] == (
        "Burlington Flats"
    )
    assert zone["season"] == 2024
    assert _profit_per_acre(truth, zone["field_id"], 2024) > 0


def test_unit_prices_carry_small_grain_seed(johnson):
    out, _truth = johnson
    ws = openpyxl.load_workbook(out / "cost_ledger.xlsx", read_only=True)["Unit Prices"]
    header = next(ws.iter_rows(values_only=True))
    assert header[-2:] == ("Seed Wheat ($/unit)", "Seed Canola ($/unit)")


def test_readme_names_the_farm(johnson):
    out, _truth = johnson
    text = (out / "README.md").read_text()
    assert "Johnson Farm (Farm 2)" in text and "Pothole Half" in text
    assert json.loads((out / "ground_truth.json").read_text())["generator"]["farm"] == "johnson"
