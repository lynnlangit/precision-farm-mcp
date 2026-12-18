"""Weather, soil and as-applied lookups (farm_core.field_conditions): the
figures the weather-history and as-applied servers hand to the narrator.
Checked against the raw generated files and ground_truth.json, not against
the module's own arithmetic.
"""

import csv
import json
from pathlib import Path

import pytest

from farm_core import field_conditions as fc
from farm_core.reconciliation import UAN32_LB_N_PER_GAL

DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "synthetic"


def _raw_precip() -> dict[int, float]:
    totals = {}
    for path in sorted((DATA_DIR / "weather").glob("weather_*.csv")):
        with path.open(newline="") as f:
            rows = list(csv.DictReader(f))
        totals[int(rows[0]["season"])] = sum(float(r["precip_mm"]) for r in rows)
    return totals


def test_forced_drought_season_is_the_driest_on_record(farm_snapshot, ground_truth):
    season = ground_truth["weathershortfall"]["season"]
    w = fc.season_weather_summary(farm_snapshot, season)
    raw = _raw_precip()
    assert w["total_precip_mm"] == round(raw[season], 1)
    assert w["farm_average_precip_mm"] == round(sum(raw.values()) / len(raw), 1)
    assert w["num_seasons_compared"] == len(raw)
    assert w["precip_rank_driest"] == 1
    assert w["pct_vs_farm_average"] < 0
    assert w["precip_short_of_need_mm"] == round(w["crop_water_need_mm"] - w["total_precip_mm"], 1)


def test_wettest_season_ranks_last(farm_snapshot):
    raw = _raw_precip()
    wettest = max(raw, key=raw.get)
    w = fc.season_weather_summary(farm_snapshot, wettest)
    assert w["precip_rank_driest"] == len(raw)
    assert w["precip_short_of_need_mm"] == 0.0


def test_unknown_season_is_a_refusal(farm_snapshot):
    with pytest.raises(fc.LookupRefused) as e:
        fc.season_weather_summary(farm_snapshot, 1999)
    assert e.value.code == "invalid_input"


def test_field_soil_and_farm_range(farm_snapshot):
    with (DATA_DIR / "weather" / "soil_awc.csv").open(newline="") as f:
        awc = {r["field_name"]: float(r["awc_in"]) for r in csv.DictReader(f)}
    s = fc.field_soil_summary(farm_snapshot, "Coulee Field")
    assert s["awc_in"] == awc["Coulee Field"]
    assert s["farm_min_awc_in"] <= s["awc_in"] <= s["farm_max_awc_in"]
    assert awc[s["min_field_name"]] == s["farm_min_awc_in"]
    assert awc[s["max_field_name"]] == s["farm_max_awc_in"]


def test_field_soil_resolves_a_renamed_field(farm_snapshot, ground_truth):
    renamed = next(e for e in ground_truth["identity_events"] if e["type"] == "rename")
    names = ground_truth["canonical_fields"][renamed["field_id"]]["display_name_by_season"]
    old = names[min(names, key=int)]
    new = names[max(names, key=int)]
    s = fc.field_soil_summary(farm_snapshot, old)
    assert s["asked_name"] == old
    assert s["field_name"] == new


def test_unknown_field_soil_is_a_refusal(farm_snapshot):
    with pytest.raises(fc.LookupRefused) as e:
        fc.field_soil_summary(farm_snapshot, "No Such Field")
    assert e.value.code == "not_found"


def _uan_season(ground_truth) -> int:
    return min(
        d["season"]
        for d in ground_truth["defects"]
        if d["type"] == "unit_inconsistency" and "gal/ac" in d["detail"]
    )


def test_applied_inputs_convert_uan_gallons_to_lb_n(farm_snapshot, ground_truth):
    season = _uan_season(ground_truth)
    a = fc.applied_inputs(farm_snapshot, "Coulee Field", season)
    n = next(e for e in a["applied_inputs"] if e["input"] == "nitrogen")
    assert n["as_logged_unit"] == "gal/ac"
    assert n["converted"] is True
    assert n["unit"] == "lb N/ac"
    assert n["rate"] == round(n["as_logged_rate"] * UAN32_LB_N_PER_GAL, 1)
    assert a["nitrogen_lb_n_ac"] == n["rate"]
    assert [e["input"] for e in a["applied_inputs"]] == [
        "seed", "nitrogen", "phosphorus", "potassium", "herbicide"
    ]
    assert a["crop"] == ground_truth["canonical_fields"]["root_11"]["crop_by_season"][str(season)]


def test_applied_inputs_before_logs_start_is_empty_not_an_error(farm_snapshot):
    a = fc.applied_inputs(farm_snapshot, "Coulee Field", 2019)
    assert a["logged"] is False
    assert a["applied_inputs"] == []
    assert a["nitrogen_lb_n_ac"] is None
    assert 2019 not in a["logged_seasons"]


def test_applied_inputs_for_a_field_that_did_not_exist_that_season(farm_snapshot):
    with pytest.raises(fc.LookupRefused) as e:
        fc.applied_inputs(farm_snapshot, "Elevator Forty", 2023)  # merged after 2021
    assert e.value.code == "not_found"


def test_nitrogen_history_groups_by_crop(farm_snapshot, ground_truth):
    h = fc.nitrogen_history(farm_snapshot, "Section Corner")
    seasons = [r["season"] for r in h["nitrogen_by_season"]]
    assert seasons == sorted(seasons) and h["logs_start_season"] == seasons[0]
    for crop, c in h["nitrogen_by_crop"].items():
        rates = [r["n_lb_n_ac"] for r in h["nitrogen_by_season"] if r["crop"] == crop]
        assert c["min_lb_n_ac"] == min(rates)
        assert c["max_lb_n_ac"] == max(rates)
        assert c["spread_lb_n_ac"] == round(max(rates) - min(rates), 1)
    # Every gal/ac season is converted; lb N/ac seasons pass through.
    for r in h["nitrogen_by_season"]:
        expected = r["as_logged_rate"] * (UAN32_LB_N_PER_GAL if r["converted"] else 1)
        assert r["n_lb_n_ac"] == round(expected, 1)
        assert r["converted"] == (r["as_logged_unit"] == "gal/ac")


# -- the weeding robot ------------------------------------------------------

CLEAN_DIR = DATA_DIR.parent / "synthetic-clean"


def test_herbicide_history_converts_the_robots_liters_and_hectares(farm_snapshot, ground_truth):
    robot_gt = ground_truth["weeding_robot"]
    h = fc.herbicide_history(farm_snapshot, robot_gt["field_name"])
    robot = h["herbicide_by_season"][-1]
    assert (robot["season"], robot["method"], robot["robot"]) == (
        robot_gt["season"], "weeding robot", robot_gt["robot"]
    )
    assert robot["converted"] is True
    assert (robot["as_logged_herbicide_unit"], robot["as_logged_area_unit"]) == ("L", "ha")
    assert robot["as_logged_herbicide"] * fc.QUARTS_PER_LITER / robot["acres"] == pytest.approx(
        robot["herbicide_qt_ac"], abs=0.005
    )
    assert robot["herbicide_qt_ac"] == robot_gt["herbicide_qt_ac"]
    assert robot["acres_sprayed"] == robot_gt["acres_sprayed"]
    assert h["robot_seasons"] == [robot_gt["season"]]


def test_herbicide_comparison_uses_only_sprayer_seasons_of_the_same_crop(farm_snapshot, ground_truth):
    robot_gt = ground_truth["weeding_robot"]
    h = fc.herbicide_history(farm_snapshot, robot_gt["field_name"])
    c = h["comparison"]
    sprayer = [r for r in h["herbicide_by_season"] if r["method"] == "broadcast sprayer"]
    assert c["sprayer_seasons"] == [r["season"] for r in sprayer if r["crop"] == robot_gt["crop"]]
    avg = round(sum(r["herbicide_qt_ac"] for r in sprayer) / len(sprayer), 2)
    assert c["sprayer_avg_qt_ac"] == avg
    assert c["robot_used"] == "less"
    assert c["difference_qt_ac"] == round(avg - robot_gt["herbicide_qt_ac"], 2)
    assert c["pct_difference"] == round(100 * c["difference_qt_ac"] / avg)


def test_no_robot_means_no_comparison(farm_snapshot):
    h = fc.herbicide_history(farm_snapshot, "Coulee Field")
    assert h["robot_seasons"] == [] and h["comparison"] is None
    assert {r["method"] for r in h["herbicide_by_season"]} == {"broadcast sprayer"}
    assert [r["season"] for r in h["herbicide_by_season"]] == [2022, 2023, 2024, 2025]


def test_applied_inputs_show_the_robots_herbicide(farm_snapshot, ground_truth):
    robot_gt = ground_truth["weeding_robot"]
    a = fc.applied_inputs(farm_snapshot, robot_gt["field_name"], robot_gt["season"])
    herbicide = [e for e in a["applied_inputs"] if e["input"] == "herbicide"]
    assert len(herbicide) == 1
    assert herbicide[0]["rate"] == robot_gt["herbicide_qt_ac"]
    assert "weeding robot" in herbicide[0]["product"]
    assert herbicide[0]["as_logged_unit"] == "L total"


def test_farm_1_robot_gives_the_same_answer_without_converting():
    from farm_core import confirm, pipeline

    if not (CLEAN_DIR / "cost_ledger.xlsx").exists():
        pytest.skip("Farm 1A data not generated")
    clean = pipeline.build_farm_snapshot(CLEAN_DIR, confirm.auto_approve)
    h = fc.herbicide_history(clean, "West 120")
    robot = h["herbicide_by_season"][-1]
    assert robot["converted"] is False
    assert (robot["as_logged_herbicide_unit"], robot["as_logged_area_unit"]) == ("qt", "ac")
    gt = json.loads((CLEAN_DIR / "ground_truth.json").read_text())["weeding_robot"]
    assert robot["herbicide_qt_ac"] == gt["herbicide_qt_ac"]


def test_robot_log_with_mixed_units_is_refused(farm_snapshot, ground_truth):
    robot_gt = ground_truth["weeding_robot"]
    con = farm_snapshot.con
    con.execute(
        "UPDATE robot_passes SET herbicide_unit = 'qt' WHERE pass_number = 2 AND season = ?",
        [robot_gt["season"]],
    )
    try:
        with pytest.raises(fc.LookupRefused):
            fc.herbicide_history(farm_snapshot, robot_gt["field_name"])
    finally:
        con.execute(
            "UPDATE robot_passes SET herbicide_unit = 'L' WHERE pass_number = 2 AND season = ?",
            [robot_gt["season"]],
        )
