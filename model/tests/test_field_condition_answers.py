"""Template answers and the units check for the weather, soil and
as-applied question types. No model call: template_answer and the checks
are plain code, so these run anywhere.
"""

from farm_model.narrator import template_answer
from farm_model.verification import (
    check_narration_grounded,
    check_units_consistent,
    failed_semantic_checks,
)

WEATHER = {
    "season": 2018,
    "total_precip_mm": 172.6,
    "farm_average_precip_mm": 434.4,
    "pct_vs_farm_average": -60,
    "num_seasons_compared": 10,
    "precip_rank_driest": 1,
    "crop_water_need_mm": 450.0,
    "precip_short_of_need_mm": 277.4,
    "heat_stress_days": 82,
    "farm_average_heat_stress_days": 80.6,
    "heat_stress_threshold_c": 32.0,
}

SOIL = {
    "field_name": "Sheyenne Bottom",
    "asked_name": "River Bottom",
    "awc_in": 8.93,
    "farm_min_awc_in": 4.08,
    "min_field_name": "West 120",
    "farm_max_awc_in": 8.93,
    "max_field_name": "Sheyenne Bottom",
    "num_current_fields": 11,
}


def _input(kind, product, rate, unit, logged_rate=None, logged_unit=None):
    return {
        "input": kind,
        "product": product,
        "rate": rate,
        "unit": unit,
        "as_logged_rate": logged_rate if logged_rate is not None else rate,
        "as_logged_unit": logged_unit or unit,
        "converted": logged_unit == "gal/ac",
    }


APPLIED = {
    "field_name": "Coulee Field",
    "asked_name": "Coulee Field",
    "season": 2023,
    "crop": "corn",
    "logged": True,
    "logged_seasons": [2022, 2023, 2024, 2025],
    "applied_inputs": [
        _input("seed", "Seed - Corn Hybrid", 35.7, "kseeds/ac"),
        _input("nitrogen", "UAN 32% (32-0-0)", 145.9, "lb N/ac", 41.22, "gal/ac"),
        _input("phosphorus", "MAP (11-52-0)", 53.1, "lb P2O5/ac", 53.1, "lb_P2O5/ac"),
        _input("potassium", "Potash (0-0-60)", 56.8, "lb K2O/ac", 56.8, "lb_K2O/ac"),
        _input("herbicide", "Glyphosate + Residual Herbicide", 2.52, "qt/ac"),
    ],
    "nitrogen_lb_n_ac": 145.9,
    "uan32_lb_n_per_gal": 3.5392,
}

HISTORY = {
    "field_name": "Section Corner",
    "asked_name": "Section Corner",
    "nitrogen_by_season": [
        {"season": 2022, "field_name": "Section Corner", "crop": "soybean", "product": "Anhydrous Ammonia (82-0-0)",
         "n_lb_n_ac": 5.2, "as_logged_rate": 5.2, "as_logged_unit": "lb_N/ac", "converted": False},
        {"season": 2023, "field_name": "Section Corner", "crop": "corn", "product": "UAN 32% (32-0-0)",
         "n_lb_n_ac": 160.6, "as_logged_rate": 45.38, "as_logged_unit": "gal/ac", "converted": True},
        {"season": 2024, "field_name": "Section Corner", "crop": "soybean", "product": "Anhydrous Ammonia (82-0-0)",
         "n_lb_n_ac": 6.2, "as_logged_rate": 6.2, "as_logged_unit": "lb_N/ac", "converted": False},
        {"season": 2025, "field_name": "Section Corner", "crop": "corn", "product": "UAN 32% (32-0-0)",
         "n_lb_n_ac": 141.3, "as_logged_rate": 39.92, "as_logged_unit": "gal/ac", "converted": True},
    ],
    "nitrogen_by_crop": {
        "corn": {"num_seasons": 2, "min_lb_n_ac": 141.3, "min_season": 2025,
                 "max_lb_n_ac": 160.6, "max_season": 2023, "spread_lb_n_ac": 19.3},
        "soybean": {"num_seasons": 2, "min_lb_n_ac": 5.2, "min_season": 2022,
                    "max_lb_n_ac": 6.2, "max_season": 2024, "spread_lb_n_ac": 1.0},
    },
    "logs_start_season": 2022,
    "uan32_lb_n_per_gal": 3.5392,
}


def _assert_lead_passes(payload, question):
    lead = template_answer(question, payload)
    assert check_narration_grounded(lead, payload, question=question).is_grounded, lead
    assert failed_semantic_checks(lead, payload) == [], lead
    return lead


def test_weather_lead():
    lead = _assert_lead_passes(WEATHER, "How dry was 2018?")
    assert "172.6 mm" in lead
    assert "60% below the 10-season farm average of 434.4 mm" in lead
    assert "driest of the 10 seasons" in lead
    assert "277.4 mm short of the 450 mm" in lead
    assert "82 days topped 32 °C" in lead


def test_weather_lead_for_a_wet_season():
    wet = {**WEATHER, "season": 2025, "total_precip_mm": 632.5, "pct_vs_farm_average": 46,
           "precip_rank_driest": 10, "precip_short_of_need_mm": 0.0}
    lead = _assert_lead_passes(wet, "How wet was 2025?")
    assert "46% above" in lead and "wettest" in lead and "covers the 450 mm" in lead


def test_soil_lead_names_the_rename_and_the_range():
    lead = _assert_lead_passes(SOIL, "How much water does River Bottom's soil hold?")
    assert lead.startswith("“River Bottom” is recorded as Sheyenne Bottom.")
    assert "8.93 inches" in lead and "the most of any current field" in lead
    assert "4.08 in (West 120)" in lead


def test_applied_inputs_lead_shows_lb_n_and_the_conversion():
    lead = _assert_lead_passes(APPLIED, "What did I put on Coulee Field in 2023?")
    assert "nitrogen at 145.9 lb N/ac" in lead
    assert "logged as 41.22 gal/ac of UAN 32%, converted at 3.5392 lb N per gallon" in lead


def test_applied_inputs_before_logs_start():
    payload = {**APPLIED, "season": 2019, "logged": False, "applied_inputs": [],
               "nitrogen_lb_n_ac": None}
    lead = _assert_lead_passes(payload, "What did I put on Coulee Field in 2019?")
    assert "no as-applied log for Coulee Field in 2019" in lead
    assert "2022-2025 only" in lead


def test_nitrogen_history_lead_keeps_crops_apart():
    lead = _assert_lead_passes(HISTORY, "Did I put the same nitrogen on Section Corner every year?")
    assert "2023 corn 160.6 (logged as 45.38 gal/ac" in lead
    assert "In corn years it ranged from 141.3 (2025) to 160.6 (2023), a spread of 19.3" in lead
    assert "In soybean years it ranged from 5.2 (2022) to 6.2 (2024)" in lead
    assert "no as-applied log before 2022" in lead


# -- the units check ---------------------------------------------------------


def test_units_check_catches_gallons_read_as_pounds():
    bad = "Coulee Field got only 41.22 lb of nitrogen in 2023."
    assert not check_units_consistent(bad, APPLIED)
    assert "units" in failed_semantic_checks(bad, APPLIED)
    # The same number with its real unit passes.
    assert check_units_consistent("The log shows 41.22 gal/ac of UAN 32%.", APPLIED)


def test_units_check_catches_soil_inches_read_as_rain():
    assert not check_units_consistent("Sheyenne Bottom got 8.93 mm of water.", SOIL)
    assert check_units_consistent("Sheyenne Bottom's soil holds 8.93 inches.", SOIL)


def test_units_check_catches_rain_in_the_wrong_unit():
    assert not check_units_consistent("2018 had 172.6 inches of rain.", WEATHER)
    assert check_units_consistent("2018 had about 173 mm of rain.", WEATHER)


def test_units_check_ignores_years_after_in():
    assert check_units_consistent("Nitrogen rose to 160.6 in 2023.", HISTORY)


def test_units_check_leaves_other_payloads_alone():
    assert check_units_consistent("It lost 12 lb of something.", {"verdict": "bad_year"})


# The weeding robot (Farm 1B: its own log in liters and hectares, converted).
_SPRAYER = [
    {"season": s, "field_name": "West 120", "crop": "corn", "method": "broadcast sprayer",
     "herbicide_qt_ac": q}
    for s, q in ((2022, 3.2), (2023, 2.89), (2024, 2.09))
]
ROBOT = {
    "field_name": "West 120",
    "asked_name": "West 120",
    "herbicide_by_season": [
        *_SPRAYER,
        {"season": 2025, "field_name": "West 120", "crop": "corn", "method": "weeding robot",
         "robot": "Prairie Hoe", "passes": 3, "herbicide_qt_ac": 0.55, "sprayed_rate_qt_ac": 2.7,
         "acres": 113.8, "acres_sprayed": 23.0, "pct_acres_sprayed": 20,
         "weeds_removed_blade": 51789, "weeds_spot_sprayed": 10848, "converted": True,
         "as_logged_herbicide": 58.76, "as_logged_herbicide_unit": "L",
         "as_logged_area_sprayed": 9.29, "as_logged_area_unit": "ha"},
    ],
    "robot_seasons": [2025],
    "robot": "Prairie Hoe",
    "comparison": {"crop": "corn", "robot_season": 2025, "robot_qt_ac": 0.55,
                   "sprayer_seasons": [2022, 2023, 2024], "num_sprayer_seasons": 3,
                   "sprayer_avg_qt_ac": 2.73, "difference_qt_ac": 2.18, "pct_difference": 80,
                   "robot_used": "less"},
    "logs_start_season": 2022,
}
NO_ROBOT = {
    "field_name": "Coulee Field",
    "asked_name": "Coulee Field",
    "herbicide_by_season": [
        {"season": s, "field_name": "Coulee Field", "crop": "corn", "method": "broadcast sprayer",
         "herbicide_qt_ac": q}
        for s, q in ((2022, 2.16), (2023, 2.52), (2024, 3.29), (2025, 2.74))
    ],
    "robot_seasons": [],
    "robot": None,
    "comparison": None,
    "logs_start_season": 2022,
}


def test_robot_lead_compares_like_crops_and_shows_the_conversion():
    lead = _assert_lead_passes(ROBOT, "Did the robot cut my herbicide use on West 120?")
    assert "the Prairie Hoe weeding robot replaced the broadcast sprayer" in lead
    assert "0.55 qt/ac of herbicide averaged over the whole field" in lead
    assert "(2.7 qt/ac on the sprayed spots)" in lead
    assert "The robot logged 58.76 L on 9.29 ha, converted" in lead
    assert "2.73 qt/ac on average in the 3 other corn seasons (2022 3.2, 2023 2.89, 2024 2.09)" in lead
    assert "2.18 qt/ac (80%) less" in lead
    assert "1 robot season with 3 sprayer seasons" in lead


def test_robot_lead_when_the_robot_used_more():
    more = {**ROBOT, "comparison": {**ROBOT["comparison"], "robot_used": "more"}}
    lead = _assert_lead_passes(more, "Did the robot cut my herbicide use on West 120?")
    assert "2.18 qt/ac (80%) more." in lead


def test_no_robot_lead_lists_the_sprayer_seasons():
    lead = _assert_lead_passes(NO_ROBOT, "What about Coulee Field?")
    assert lead.startswith("No weeding robot ran on Coulee Field")
    assert "2022 2.16, 2023 2.52, 2024 3.29, 2025 2.74" in lead


def test_applied_inputs_names_the_robot_herbicide():
    robot_input = {**_input("herbicide", "Herbicide spot-sprayed by the Prairie Hoe weeding robot",
                            0.55, "qt/ac", 58.76, "L total"), "converted": True}
    payload = {**APPLIED, "field_name": "West 120", "season": 2025,
               "applied_inputs": [*APPLIED["applied_inputs"][:4], robot_input]}
    lead = _assert_lead_passes(payload, "What did I put on West 120 in 2025?")
    assert "herbicide at 0.55 qt/ac (spot-sprayed by a weeding robot)" in lead


def test_units_check_catches_liters_read_as_quarts():
    assert not check_units_consistent("The robot used 58.76 qt in all.", ROBOT)
    assert check_units_consistent("The robot logged 58.76 L in all.", ROBOT)
    assert not check_units_consistent("It sprayed 9.29 acres.", ROBOT)
    assert check_units_consistent("It sprayed 9.29 ha, or 23 acres.", ROBOT)


def test_robot_money_or_yield_claims_are_withheld():
    for sentence in (
        "The robot saved you money on West 120.",
        "That cut your herbicide cost on West 120.",
        "The robot likely raised your corn yield.",
        "The lease paid for itself in one season.",
    ):
        assert "unsupported_cause" in failed_semantic_checks(sentence, ROBOT), sentence
    ok = "The robot pulled most weeds with its blade and sprayed only 20% of the acres."
    assert failed_semantic_checks(ok, ROBOT) == []
    # Only herbicide answers: a profit answer may talk about money.
    assert "unsupported_cause" not in failed_semantic_checks(
        "That cost you money.", {"results": [{"profit": -5.0}]}
    )
