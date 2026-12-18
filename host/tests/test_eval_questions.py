"""Automated version of docs/EVAL_QUESTIONS.md's 16 evaluation questions
(tool level -- test_eval_nl.py runs the same questions through the parser).
Each is independent, read-only, and checked against a single verifiable
figure from data/synthetic/ground_truth.json (seed 42) -- see that doc for
the full rationale behind each question's inclusion.

Dollar figures are pinned twice: as exact pipeline goldens (regression), and
against ground_truth.json within a few cents. The answer key is computed from
the same cent-rounded values the raw files record, so any gap beyond float
rounding means the pipeline (or the generator) changed behavior.
"""

import json
from pathlib import Path

from farm_host.mcp_client import MCPFleet

_GROUND_TRUTH = json.loads(
    (Path(__file__).resolve().parents[2] / "data" / "synthetic" / "ground_truth.json").read_text()
)
# Per field-season the pipeline matches the key to within 2 cents (float
# rounding at a half-cent boundary); multi-season totals accumulate that.
_CENTS_PER_SEASON = 0.02


def _gt_profit(display_name: str, season: int) -> float:
    for root_id, field in _GROUND_TRUTH["canonical_fields"].items():
        if field["display_name_by_season"].get(str(season)) == display_name:
            return _GROUND_TRUTH["profitability"][root_id][str(season)]["profit"]
    raise KeyError((display_name, season))


def _assert_matches_ground_truth(display_name: str, seasons: list[int], pipeline_total: float):
    expected = round(sum(_gt_profit(display_name, s) for s in seasons), 2)
    assert abs(pipeline_total - expected) <= _CENTS_PER_SEASON * len(seasons) + 1e-9, (
        f"{display_name} {seasons}: pipeline {pipeline_total} vs ground truth {expected}"
    )


async def test_q1_marginal_field_is_a_chronic_loss_pattern():
    async with MCPFleet(["report-export"]) as fleet:
        result = await fleet.call(
            "report-export", "bad_field_or_bad_year", field_name="Marginal Eighty"
        )
    r = result.data
    assert r["verdict"] == "bad_field"
    assert r["evidence"]["loss_rate"] == 1.0


async def test_q2_east_80_is_a_genuine_one_season_outlier():
    async with MCPFleet(["report-export"]) as fleet:
        result = await fleet.call("report-export", "bad_field_or_bad_year", field_name="East 80")
    r = result.data
    assert r["verdict"] == "bad_year"
    assert r["evidence"]["outlier_seasons"] == [2020]
    assert r["evidence"]["median_profit_per_acre"] == 68.19  # doc: $68.19
    # Modeled attribution is self-describing: bu/ac yield, not profit (P3).
    attribution = r["modeled"]["attribution"][0]
    assert attribution["season"] == 2020
    assert "not dollars" in attribution["units"]
    assert set(attribution["meaning"]) == {"season_effect", "field_effect", "residual"}


async def test_q3_south_160_south_is_a_normal_unremarkable_field():
    async with MCPFleet(["report-export"]) as fleet:
        result = await fleet.call(
            "report-export", "bad_field_or_bad_year", field_name="South 160 South"
        )
    r = result.data
    assert r["verdict"] == "consistently_profitable"
    assert r["evidence"]["loss_rate"] == 0.17
    assert r["evidence"]["num_loss_seasons"] == 1
    assert r["evidence"]["num_seasons"] == 6


async def test_q4_ranking_over_relative_five_year_window():
    async with MCPFleet(["report-export"]) as fleet:
        result = await fleet.call(
            "report-export", "which_fields_made_money", seasons=[2021, 2022, 2023, 2024, 2025]
        )
    r = result.data
    assert r["results"][0]["display_name"] == "East 80"
    assert r["results"][0]["total_profit"] == 135533.57
    _assert_matches_ground_truth("East 80", [2021, 2022, 2023, 2024, 2025],
                                 r["results"][0]["total_profit"])
    assert r["results"][-1]["display_name"] == "Marginal Eighty"
    assert r["results"][-1]["total_profit"] == -112044.66
    _assert_matches_ground_truth("Marginal Eighty", [2021, 2022, 2023, 2024, 2025],
                                 r["results"][-1]["total_profit"])
    assert r["num_fields"] == len(r["results"])
    assert r["num_fields_made_money"] == sum(1 for x in r["results"] if x["total_profit"] > 0)


async def test_q5_ranking_over_explicit_named_years():
    async with MCPFleet(["report-export"]) as fleet:
        result = await fleet.call("report-export", "which_fields_made_money", seasons=[2019, 2020])
    r = result.data
    assert r["results"][0]["display_name"] == "Depot Forty"
    assert r["results"][0]["total_profit"] == 17551.4
    _assert_matches_ground_truth("Depot Forty", [2019, 2020], r["results"][0]["total_profit"])


async def test_q6_naming_drift_resolution():
    async with MCPFleet(["field-registry"]) as fleet:
        result = await fleet.call(
            "field-registry", "resolve_field_name", raw_name="north eighty", season=2017
        )
    r = result.data
    assert r["canonical_boundary_name"] == "N 80"
    assert r["method"] == "alias"


async def test_q7_home_quarter_2019_monitor_disagrees_with_scale_tickets():
    """The doc's eval 7 (DEF-CAL-2019-root_03): +6.9%, 5,008 vs 4,684 bu."""
    async with MCPFleet(["yield-history"]) as fleet:
        result = await fleet.call(
            "yield-history", "get_yield_reconciliation", field_name="Home Quarter", season=2019
        )
    r = result.data
    assert r["totals_discrepancy"] is True
    assert round(r["pct_diff"] * 100, 1) == 6.9
    assert round(r["monitor_total_bu"]) == 5008
    assert round(r["scale_total_bu"]) == 4684


async def test_q7b_coulee_field_2021_negative_calibration_error():
    """A second, negative-direction calibration defect (DEF-CAL-2021-root_11)."""
    async with MCPFleet(["yield-history"]) as fleet:
        result = await fleet.call(
            "yield-history", "get_yield_reconciliation", field_name="Coulee Field", season=2021
        )
    r = result.data
    assert r["totals_discrepancy"] is True
    assert round(r["pct_diff"] * 100, 1) == -3.4
    # Display rounding at the server layer: no 15-digit floats reach the user.
    assert r["monitor_total_bu"] == round(r["monitor_total_bu"], 1)
    assert r["scale_total_bu"] == round(r["scale_total_bu"], 1)
    assert r["pct_diff"] == round(r["pct_diff"], 4)


async def test_q8_coverage_gap_totals_alone_would_miss():
    async with MCPFleet(["yield-history"]) as fleet:
        result = await fleet.call(
            "yield-history",
            "get_yield_reconciliation",
            field_name="Marginal Eighty",
            season=2024,
        )
    r = result.data
    assert r["coverage_gap_flagged"] is True
    assert r["totals_discrepancy"] is False


async def test_q9_ledger_entry_does_not_match_its_own_inputs():
    async with MCPFleet(["cost-ledger"]) as fleet:
        result = await fleet.call(
            "cost-ledger", "get_cost_reconciliation", field_name="Sheyenne Bottom", season=2022
        )
    r = result.data
    seed = next(item for item in r["results"] if item["line_item"] == "seed")
    assert seed["outlier_flagged"] is True
    assert seed["ledger_cost_per_ac"] == 95.55
    # Display rounding at the server layer (P5): cents and 0.01% only.
    for item in r["results"]:
        assert item["as_applied_derived_cost_per_ac"] == round(item["as_applied_derived_cost_per_ac"], 2)
        assert item["pct_diff"] == round(item["pct_diff"], 4)


async def test_q10_field_that_no_longer_exists_is_refused_not_guessed():
    async with MCPFleet(["field-registry"]) as fleet:
        result = await fleet.call(
            "field-registry", "resolve_field_name", raw_name="Township Rd 12", season=2020
        )
        last_season = await fleet.call(
            "field-registry", "resolve_field_name", raw_name="Township Rd 12", season=2019
        )
    r = result.data
    assert r["code"] == "not_found"
    # The boundary is exact: the lease ended after 2019, so 2019 still resolves.
    assert "code" not in last_season.data


async def test_q11_hidden_bad_zone_inside_a_profitable_field():
    """DEF-BADZONE-2024-root_12: zone 0 loses money, the field total doesn't show it."""
    async with MCPFleet(["report-export"]) as fleet:
        result = await fleet.call(
            "report-export", "zone_profitability", field_name="Section Corner", season=2024
        )
    r = result.data
    zone0 = next(z for z in r["zones"] if z["zone_index"] == 0)
    assert zone0["available"] is True
    assert zone0["profit"] < 0
    assert zone0["profit"] == -11943.49  # pipeline golden
    assert r["field_profit"] > 0
    assert r["field_profit"] == 5897.56  # pipeline golden
    _assert_matches_ground_truth("Section Corner", [2024], r["field_profit"])
    # The shortfall is confined to zone 0: every other measurable zone made money.
    others = [z for z in r["zones"] if z["zone_index"] != 0 and z["available"]]
    assert others and all(z["profit"] > 0 for z in others)


async def test_q12_forced_drought_season_is_the_driest():
    """DEF-WEATHERSHORTFALL-2018-root_01: the forced drought season."""
    ws = _GROUND_TRUTH["weathershortfall"]
    async with MCPFleet(["weather-history"]) as fleet:
        result = await fleet.call("weather-history", "get_season_weather", season=ws["season"])
    r = result.data
    assert r["total_precip_mm"] == 172.6  # pipeline golden
    assert r["farm_average_precip_mm"] == 434.4
    assert r["precip_rank_driest"] == 1
    assert r["num_seasons_compared"] == 10
    assert r["precip_short_of_need_mm"] == 277.4


async def test_q13_field_soil_water_capacity():
    async with MCPFleet(["weather-history"]) as fleet:
        result = await fleet.call("weather-history", "get_field_soil", field_name="Coulee Field")
    r = result.data
    assert r["awc_in"] == 6.93
    assert (r["min_field_name"], r["farm_min_awc_in"]) == ("West 120", 4.08)


async def test_q14_applied_inputs_convert_uan_gallons():
    """DEF-UNIT-2023: nitrogen logged in gal/ac of UAN 32% must be converted."""
    async with MCPFleet(["as-applied"]) as fleet:
        result = await fleet.call(
            "as-applied", "get_applied_inputs", field_name="Coulee Field", season=2023
        )
    r = result.data
    n = next(e for e in r["applied_inputs"] if e["input"] == "nitrogen")
    assert (n["as_logged_rate"], n["as_logged_unit"]) == (41.22, "gal/ac")
    assert (n["rate"], n["unit"]) == (145.9, "lb N/ac")
    assert r["nitrogen_lb_n_ac"] == 145.9


async def test_q14b_season_before_logs_is_empty_not_refused():
    async with MCPFleet(["as-applied"]) as fleet:
        result = await fleet.call(
            "as-applied", "get_applied_inputs", field_name="Coulee Field", season=2019
        )
    r = result.data
    assert "code" not in r
    assert r["logged"] is False and r["applied_inputs"] == []


async def test_q15_nitrogen_history_by_crop():
    async with MCPFleet(["as-applied"]) as fleet:
        result = await fleet.call(
            "as-applied", "get_nitrogen_history", field_name="Section Corner"
        )
    r = result.data
    assert [(x["season"], x["n_lb_n_ac"]) for x in r["nitrogen_by_season"]] == [
        (2022, 5.2), (2023, 160.6), (2024, 6.2), (2025, 141.3)
    ]
    corn = r["nitrogen_by_crop"]["corn"]
    assert (corn["min_lb_n_ac"], corn["max_lb_n_ac"], corn["spread_lb_n_ac"]) == (141.3, 160.6, 19.3)
    assert r["logs_start_season"] == 2022


async def test_q16_weeding_robot_herbicide():
    async with MCPFleet(["as-applied"]) as fleet:
        result = await fleet.call("as-applied", "get_herbicide_history", field_name="West 120")
    r = result.data
    assert [(x["season"], x["method"], x["herbicide_qt_ac"]) for x in r["herbicide_by_season"]] == [
        (2022, "broadcast sprayer", 3.2),
        (2023, "broadcast sprayer", 2.89),
        (2024, "broadcast sprayer", 2.09),
        (2025, "weeding robot", 0.55),
    ]
    robot = r["herbicide_by_season"][-1]
    # Farm 1B's robot logs liters and hectares; converted before comparing.
    assert robot["converted"] is True
    assert (robot["as_logged_herbicide"], robot["as_logged_herbicide_unit"]) == (58.76, "L")
    assert (robot["as_logged_area_sprayed"], robot["as_logged_area_unit"]) == (9.29, "ha")
    c = r["comparison"]
    assert (c["sprayer_avg_qt_ac"], c["difference_qt_ac"], c["pct_difference"], c["robot_used"]) == (
        2.73, 2.18, 80, "less"
    )
    assert c["sprayer_seasons"] == [2022, 2023, 2024]
    gt = _GROUND_TRUTH["weeding_robot"]
    assert (gt["field_name"], gt["season"], gt["herbicide_qt_ac"]) == ("West 120", 2025, 0.55)
    assert "DEF-ROBOTUNITS-2025" in {d["defect_id"] for d in _GROUND_TRUTH["defects"]}


async def test_q16_no_robot_on_coulee_field():
    async with MCPFleet(["as-applied"]) as fleet:
        result = await fleet.call("as-applied", "get_herbicide_history", field_name="Coulee Field")
    r = result.data
    assert r["robot_seasons"] == [] and r["comparison"] is None
    assert {x["method"] for x in r["herbicide_by_season"]} == {"broadcast sprayer"}


async def test_q2_the_records_never_name_a_cause():
    """The web app's withheld-sentence example (eval 2), at tool level: East
    80's 2020 loss was hail in the ground truth, but no fact the tool returns
    names hail or the weather (the glossary's "e.g. hail" is vocabulary, not
    evidence). So the sentence gemma3:4b sometimes writes ("... due to an
    unusual weather pattern ...") fails the unsupported-cause check, and so does
    hail -- the right guess. On both farms: the profit records are identical."""
    from farm_host.farms import FARMS
    from farm_model.verification import check_no_unsupported_cause, failed_semantic_checks

    assert _GROUND_TRUTH["catastrophic_year"] == {"field_id": "root_02", "season": 2020, "cause": "hail"}
    for key in ("farm1a", "farm1b"):
        if not (FARMS[key].data_dir / "ground_truth.json").is_file():
            continue  # Farm 1A not generated here; Farm 1B always is
        async with MCPFleet(["report-export"], env_overrides=FARMS[key].server_env()) as fleet:
            r = (await fleet.call("report-export", "bad_field_or_bad_year", field_name="East 80")).data
        gemma = (
            "East 80\u2019s lower-than-usual profit in 2020 was primarily due to an unusual "
            "weather pattern that deviated from the farm's historical averages."
        )
        for guess in (gemma, "East 80's 2020 loss was most likely due to hail damage."):
            assert not check_no_unsupported_cause(guess, r), (key, guess)
            assert "unsupported_cause" in failed_semantic_checks(guess, r)
        # ...while a sentence that names no cause is not over-rejected.
        assert failed_semantic_checks("Weather explains only 5.16 bu/ac of the 2020 shortfall.", r) == []

