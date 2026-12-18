"""The farm map beside every answer (farm_web.farmmap): drawn by code from
the field_map lookup, every field and year a click-to-ask link."""

import re

from farm_web.farmmap import (
    EMPTY_MAP_HTML,
    answer_heading_html,
    crop_name,
    field_question,
    map_card_html,
    season_question,
    season_strip_html,
)


def _box(name, lon, lat, acres=100.0, crop="corn"):
    return {"name": name, "acres": acres, "crop": crop, "min_lon": lon, "max_lon": lon + 0.01,
            "min_lat": lat, "max_lat": lat + 0.006, "source_crs": "EPSG:4326"}


FIELDS = [
    _box("Marginal Eighty", -97.85, 47.35, 165.5, "soybean"),
    _box("Coulee Field", -97.83, 47.35),
    _box("South 160 North", -97.85, 47.33, 41.3),
]


def _map(selected=None):
    return {"season": 2025, "fields": FIELDS, "selected": selected}


def _selected(lost=(True,) * 3, yield_grid=True):
    grid = {"rows": 2, "cols": 2, "cells": [[35.0, None], [40.0, 42.0]], "point_count": 30,
            "points_outside": 0, "empty_cells": 1, "min": 35.0, "max": 42.0}
    return {
        "name": "Marginal Eighty", "season": 2025, "crop": "soybean", "acres": 165.5,
        "yield": grid if yield_grid else None,
        "seasons": [{"season": 2023 + i, "profit": -100.0 if lo else 50.0,
                     "profit_per_acre": -1.0 if lo else 0.5, "lost_money": lo,
                     "crop": ("corn", "soybean")[i % 2]}
                    for i, lo in enumerate(lost)],
    }


def test_every_field_is_drawn_and_asks_about_itself():
    html = map_card_html(_map())
    assert html.count('class="pf-map-field') == len(FIELDS)
    for f in FIELDS:
        assert f'data-ask="{field_question(f["name"])}"' in html
    assert "Click a field to ask about it" in html and "not by the AI" in html
    assert "pf-map-selected" not in html and "pf-yield-box" not in html


def test_the_asked_about_field_shows_its_yield_grid_in_a_labelled_box():
    html = map_card_html(_map(_selected()))
    assert html.count("pf-map-selected") == 1
    # The grid is drawn beside the map, with what it is, not inside the
    # field: growers didn't know what the small squares were.
    svg_map = html[: html.index("pf-yield-box")]
    assert "bu/ac</title>" not in svg_map
    assert html.count("bu/ac</title>") == 3  # three filled squares
    assert "Too few yield readings here" in html  # and one left grey
    assert "Marginal Eighty yield, 2025" in html
    assert "Each square is one patch of the field, from the combine." in html
    assert "grey = too few readings" in html and "30 combine readings" in html


def test_a_field_without_yield_readings_says_so():
    html = map_card_html(_map(_selected(yield_grid=False)))
    assert "No yield monitor readings for Marginal Eighty in 2025" in html


def test_nothing_to_draw_shows_the_placeholder():
    assert map_card_html(None) == EMPTY_MAP_HTML
    assert map_card_html({"season": 2025, "fields": [], "selected": None}) == EMPTY_MAP_HTML


def test_the_season_strip_marks_losses_and_asks_about_each_year():
    html = season_strip_html(_map(_selected(lost=(True, False, True))))
    assert html.count("pf-season-loss") == 2 and html.count("pf-season-profit") == 1
    assert "Profit by season:" in html and "click a year" in html
    assert ">\u201923</span>" in html  # short years: '23
    for season in (2023, 2024, 2025):
        assert f'data-ask="{season_question("Marginal Eighty", season)}"' in html
    assert len(re.findall(r"pf-season-current", html)) == 1
    assert season_strip_html(_map()) == "" and season_strip_html(None) == ""


def test_names_are_escaped():
    odd = [_box('Back <40> "lot"', -97.85, 47.35)]
    html = map_card_html({"season": 2025, "fields": odd, "selected": None})
    assert "<40>" not in html and "&lt;40&gt;" in html



def test_clicks_ask_the_question_being_talked_about():
    from farm_model.query_schema import FollowUpContext, QueryIntent

    ctx = FollowUpContext(field_name="Coulee Field", season=2023, intent=QueryIntent.APPLIED_INPUTS)
    html = map_card_html(_map(), ctx)
    assert 'data-ask="What did I put on Marginal Eighty in 2023?"' in html
    assert "bad field or just a bad year" not in html
    strip = season_strip_html(_map(_selected()), ctx)
    assert 'data-ask="What did I put on Marginal Eighty in 2024?"' in strip


def test_fields_are_tinted_by_crop_with_a_key():
    html = map_card_html(_map())
    assert html.count("pf-map-box pf-crop-corn") == 2
    assert html.count("pf-map-box pf-crop-soybean") == 1
    assert "in 2025." in html
    assert "Corn · 2 fields" in html and "Soybeans · 1 field<" in html
    assert "166 ac of soybeans in 2025" in html  # the hover text


def test_a_crop_the_tool_doesnt_know_shows_as_written():
    fields = [_box("Home Quarter", -97.85, 47.35, crop="spring wheat")]
    html = map_card_html({"season": 2025, "fields": fields, "selected": None})
    assert "pf-crop-other" in html and "Spring wheat · 1 field" in html
    assert crop_name("soybean") == "Soybeans" and crop_name("corn") == "Corn"


def test_the_answer_heading_names_the_crop_once():
    # Each year's crop is in its hover text, not written under every year.
    html = season_strip_html(_map(_selected(lost=(True, False, True))))
    assert "<small>" not in html
    assert 'title="2024, soybean: made' in html
    rotated = answer_heading_html(_map(_selected()))
    assert "Marginal Eighty · soybeans in 2025, rotated with corn" in rotated
    same = _selected()
    for s in same["seasons"]:
        s["crop"] = "soybean"
    assert "Marginal Eighty · soybeans every year" in answer_heading_html(_map(same))
    assert answer_heading_html(_map()) == "" and answer_heading_html(None) == ""
    # The map's field label is name and acres; the crop is its tint.
    assert "Marginal Eighty · 166 ac · soybean" not in map_card_html(_map(_selected()))


def test_farm_2_crops_have_their_own_tints():
    fields = [_box("Souris Bottom", -101.05, 48.27, crop="wheat"),
              _box("Coteau Hill", -101.03, 48.27, crop="canola")]
    html = map_card_html({"season": 2025, "fields": fields, "selected": None})
    assert "pf-map-box pf-crop-wheat" in html and "pf-map-box pf-crop-canola" in html
    assert "Spring wheat · 1 field" in html and "Canola · 1 field" in html
