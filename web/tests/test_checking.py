"""The answer card's "watch it get checked" pieces (farm_web.checking): what
each number points to, the records chips, the check dots and stamps, and
that the card never holds a blocked sentence."""

from __future__ import annotations

from farm_web.checking import (
    CHECKING_JS,
    check_dots_html,
    record_chips_html,
    traced_html,
)
from farm_web.farmmap import map_svg
from farm_web.pictures import season_chart_html
from farm_web.view import CHECKS, build_view
from test_view import EAST_80, _outcome, _result

FIELD_MAP = {
    "season": 2025,
    "fields": [
        {"name": "East 80", "acres": 172, "crop": "corn", "min_lon": 0, "max_lon": 1, "min_lat": 0, "max_lat": 1},
        {"name": "N 80", "acres": 134, "crop": "soybean", "min_lon": 2, "max_lon": 3, "min_lat": 0, "max_lat": 1},
    ],
    "selected": {
        "name": "East 80",
        "season": 2025,
        "crop": "corn",
        "seasons": [
            {"season": y, "profit_per_acre": -10.0 if y == 2020 else 50.0,
             "profit": 0.0, "lost_money": y == 2020, "crop": "corn"}
            for y in range(2016, 2026)
        ],
    },
}

LEAD = (
    "East 80 had a bad year, not a bad field: 2020 was a clear outlier, and its "
    "median profit across 10 recorded seasons was $68.19/ac."
)


def _targets(html: str) -> list[str]:
    import re

    return re.findall(r'data-to="([^"]+)">([^<]+)<', html)


def test_each_number_points_to_where_it_came_from():
    assert _targets(traced_html(LEAD, FIELD_MAP)) == [
        ("field:East 80", "East 80"),
        ("season:2020", "2020"),
        ("seasons", "10"),
        ("money", "$68.19/ac"),
    ]


def test_counts_of_seasons_point_to_the_picture_and_field_names_win_over_numbers():
    text = "N 80 lost money in 3 of its 10 recorded seasons; 1999 is not on record."
    assert _targets(traced_html(text, FIELD_MAP)) == [
        ("field:N 80", "N 80"),
        ("seasons", "3"),
        ("seasons", "10"),
        ("records", "1999"),
    ]


def test_traced_text_is_escaped():
    html = traced_html("<img src=x onerror=alert(1)> East 80", FIELD_MAP)
    assert "<img" not in html and "&lt;img" in html


def test_no_map_still_marks_numbers():
    assert _targets(traced_html("Lost $5.00 in 2020", None)) == [
        ("money", "$5.00"), ("records", "2020")]


def test_record_chips_one_per_kind_in_order():
    records = [
        {"kind": "cost_ledger", "label": "Cost ledger", "path": "a.xlsx", "tab": "2020",
         "count_text": "4 rows"},
        {"kind": "cost_ledger", "label": "Cost ledger", "path": "a.xlsx", "tab": "2021",
         "count_text": "5 rows"},
        {"kind": "scale_tickets", "label": "Scale tickets", "path": "s.csv",
         "count_text": "12 loads"},
    ]
    html = record_chips_html(records)
    assert html.count('class="pf-chip-rec"') == 2
    assert html.index("Cost ledger") < html.index("Scale tickets")
    assert "a.xlsx (2020): 4 rows; a.xlsx (2021): 5 rows" in html
    assert record_chips_html(None) == "" and record_chips_html([]) == ""


def test_check_dots_mark_the_failed_one():
    html = check_dots_html(CHECKS, ("unsupported_cause",))
    assert html.count('class="pf-dot ok"') == len(CHECKS) - 1
    assert html.count('class="pf-dot no"') == 1


def test_shown_sentence_gets_nine_ticks_and_a_stamp():
    view = build_view(_result(narration=_outcome(context="It lost money in 2020.")))
    html = view.answer_html
    assert "pf-checking" in html
    assert html.count('class="pf-dot ok"') == len(CHECKS)
    assert f"Passed all {len(CHECKS)} checks" in html
    assert "Every number comes from your records" in html
    assert "Watch it being checked" in html


def test_withheld_card_has_the_checking_slot_but_never_the_blocked_text():
    view = build_view(
        _result(narration=_outcome(failed=[("unsupported_cause",)], rejected=["Hail did it."]))
    )
    html = view.answer_html
    assert "pf-anim-ai" in html and 'class="pf-dot no"' in html
    assert "Failed: It doesn&#x27;t name a cause your records don&#x27;t show" in html
    assert "Hail did it." not in html  # the script copies it in from How we checked it
    assert "Hail did it." in view.checks_html


def test_map_and_picture_carry_what_the_lines_point_at():
    svg = map_svg({**FIELD_MAP, "fields": [
        {"name": "East 80", "acres": 172, "crop": "corn",
         "min_lon": -97.0, "max_lon": -96.9, "min_lat": 47.0, "max_lat": 47.1}]})
    assert 'data-field="East 80"' in svg
    assert 'data-season="2020"' in season_chart_html(EAST_80, FIELD_MAP["selected"])


def test_script_is_safe_inline():
    body = CHECKING_JS[len("<script>"):-len("</script>")]
    assert "</" not in body and "pfChecking" in body
