"""The answer's headline and its picture (farm_web.pictures).

Both are written by code from the lookup's own figures. The last tests ask
every kind of question of all three example farms, straight from the servers
(no model), and hold each headline against the calculated sentence under it,
and each bar against the field's own seasons.
"""

from __future__ import annotations

import asyncio
import re
from statistics import median

import pytest

from farm_host.cli import _INTENT_TO_SERVER, _INTENT_TO_TOOL, _tool_args, fetch_field_map
from farm_host.farms import FARMS, seasons_for
from farm_host.mcp_client import MCPFleet
from farm_model.narrator import template_answer
from farm_model.query_schema import QueryIntent, QueryObject
from farm_web.pictures import headline, picture_html, season_chart_html

VERDICT = QueryIntent.BAD_FIELD_OR_BAD_YEAR


def _selected(*profits, start=2018, name="East 80"):
    return {"name": name, "seasons": [
        {"season": start + i, "profit_per_acre": p, "lost_money": p < 0, "crop": "corn"}
        for i, p in enumerate(profits)]}


def _payload(verdict, outliers=(), losses=(), mid=50.0, total=8):
    return {"verdict": verdict, "evidence": {
        "outlier_seasons": list(outliers), "seasons_with_loss": list(losses),
        "median_profit_per_acre": mid, "num_seasons": total, "num_loss_seasons": len(losses)}}


def _bars(html):
    """{season: red?} for every bar drawn."""
    return {int(s): "pf-pic-red" in cls for cls, s in
            re.findall(r'<g class="(pf-pic-bar[^"]*)"[^>]*data-season="(\d+)"', html)}


def _hover_values(html):
    """{season: the dollars its hover text says}."""
    found = re.findall(r"<title>(\d{4})[^:]*: (\u2212?)\$([\d,]+) an acre", html)
    return {int(s): int(v.replace(",", "")) * (-1 if sign else 1) for s, sign, v in found}


def _visible(html):
    return re.sub(r"<title>.*?</title>", "", html)


# -- the picture ----------------------------------------------------------------


def test_one_standout_year_is_red_and_named_beside_its_bar():
    html = season_chart_html(
        _payload("bad_year", outliers=[2020], mid=60), _selected(40, 60, -391, 80, 90, 70, 60, 50))
    assert [s for s, red in _bars(html).items() if red] == [2020]
    assert 'class="pf-pic-note"' in html and "2020 lost $391 an acre" in html
    assert "\u2212$391" not in _visible(html)  # said once, in the note
    assert "Middle year" in html and "made $60" in html


def test_the_note_moves_to_the_title_when_there_is_no_room_beside_the_bar():
    html = season_chart_html(
        _payload("bad_year", outliers=[2020]), _selected(-90, -80, -391, -70, -60, 70, 60, 50))
    assert 'class="pf-pic-note"' not in html
    assert '<strong class="pf-pic-point">2020 lost $391 an acre</strong>' in html
    assert "\u2212$391" in _visible(html)


def test_several_standout_years_are_all_red_and_all_named():
    two = season_chart_html(
        _payload("bad_year", outliers=[2018, 2019]), _selected(-213, -253, 18, 194, 154))
    assert [s for s, red in _bars(two).items() if red] == [2018, 2019]
    assert "2018 and 2019 stand out from the rest" in two
    three = season_chart_html(
        _payload("bad_year", outliers=[2018, 2019, 2021]), _selected(-213, -253, 18, -194, 154))
    assert "2018, 2019, 2021 stand out from the rest" in three


def test_a_bad_field_marks_every_losing_season():
    html = season_chart_html(
        _payload("bad_field", losses=[2018, 2020, 2021], mid=-20), _selected(-20, 10, -30, -40))
    assert _bars(html) == {2018: True, 2019: False, 2020: True, 2021: True}
    assert "Lost money in 3 of 4 seasons" in html and "lost $20" in html


def test_no_standout_means_no_red():
    html = season_chart_html(
        _payload("consistently_profitable", losses=[2018]), _selected(-10, 40, 50, 60))
    assert not any(_bars(html).values())
    assert "pf-pic-point" not in html and "pf-pic-note" not in html


def test_a_standout_year_that_still_made_money_is_not_called_a_loss():
    html = season_chart_html(
        _payload("bad_year", outliers=[2019], mid=200), _selected(210, 5, 190, 220))
    assert "2019 made only $5 an acre" in html and "lost" not in html


def test_every_bar_asks_about_its_year_and_works_from_the_keyboard():
    html = season_chart_html(_payload("bad_year"), _selected(10, 20))
    assert html.count('tabindex="0" role="button"') == 2
    assert re.findall(r'data-ask="[^"]*(\d{4})[^"]*"', html) == ["2018", "2019"]


def test_the_short_picture_is_shorter():
    heights = [int(re.search(r'viewBox="0 0 \d+ (\d+)"', season_chart_html(
        _payload("bad_year"), _selected(10, 20), short=short)).group(1)) for short in (True, False)]
    assert heights[0] < heights[1]


def test_nothing_to_draw():
    assert season_chart_html({}, None) == "" and season_chart_html({}, {"seasons": []}) == ""
    assert picture_html(VERDICT, None, None) == ""
    # A season that broke even still has a bar to see and click.
    assert _bars(season_chart_html({}, _selected(0, 0))) == {2018: False, 2019: False}


def test_names_are_escaped():
    html = season_chart_html(_payload("bad_year"), _selected(10, name='<b>"x"</b>'))
    assert "<b>" not in html


# -- the headline ----------------------------------------------------------------


def test_headline_is_silent_rather_than_wrong():
    assert headline(None, {"verdict": "bad_year"}) is None
    assert headline(VERDICT, None) is None
    assert headline(VERDICT, {"error": "no such field", "code": "not_found"}) is None
    assert headline(QueryIntent.UNRECOGNIZED, {"x": 1}) is None


@pytest.mark.parametrize("intent,payload,words", [
    (VERDICT, {"verdict": "insufficient_data"}, "Not enough records to tell"),
    (QueryIntent.ZONE_PROFITABILITY, {"zones": [{"available": False}]},
     "Not enough yield readings to tell"),
    (QueryIntent.ZONE_PROFITABILITY,
     {"zones": [{"available": True, "profit": -5.0}, {"available": True, "profit": 9.0},
                {"available": False}]}, "1 of 2 zones lost money"),
    (QueryIntent.YIELD_RECONCILIATION, {"monitor_total_bu": None},
     "No yield monitor total to compare"),
    (QueryIntent.SEASON_WEATHER, {"pct_vs_farm_average": 0}, "About average rain"),
    (QueryIntent.APPLIED_INPUTS, {"logged": False}, "No log for that season"),
    (QueryIntent.APPLIED_INPUTS, {"logged": True, "applied_inputs": [{}]}, "1 input went on"),
    (QueryIntent.RESOLVE_FIELD_NAME, {"canonical_boundary_name": "N 80"}, "That\u2019s N 80"),
    (QueryIntent.HERBICIDE_HISTORY, {"robot_seasons": [2025], "comparison": {"robot_used": "more",
     "pct_difference": 12}}, "12% more herbicide"),
    (QueryIntent.HERBICIDE_HISTORY, {"robot_seasons": [2025], "comparison": None},
     "No sprayer season to compare"),
    (QueryIntent.NITROGEN_HISTORY, {"nitrogen_by_season": [{}, {}], "nitrogen_by_crop": {
        "corn": {"num_seasons": 1, "spread_lb_n_ac": 0}}}, "2 seasons of nitrogen on record"),
    (QueryIntent.WHICH_FIELDS_MADE_MONEY, {"results": [{"total_profit": 1.0}]},
     "1 field made money"),
])
def test_headlines_for_the_rarer_answers(intent, payload, words):
    assert headline(intent, payload) == words


# -- every kind of question, on all three farms ----------------------------------

ONE_FIELD = (VERDICT, QueryIntent.FIELD_SOIL, QueryIntent.NITROGEN_HISTORY,
             QueryIntent.HERBICIDE_HISTORY)
FIELD_AND_SEASON = (QueryIntent.ZONE_PROFITABILITY, QueryIntent.YIELD_RECONCILIATION,
                    QueryIntent.COST_RECONCILIATION, QueryIntent.APPLIED_INPUTS)


async def _farm_answers(key: str) -> list[tuple]:
    farm, seasons = FARMS[key], seasons_for(key)
    out = []
    async with MCPFleet(sorted(set(_INTENT_TO_SERVER.values())), env_overrides=farm.server_env()) as fleet:

        async def ask(intent, **args):
            query = QueryObject(intent=intent, **args)
            data = (await fleet.call(_INTENT_TO_SERVER[intent], _INTENT_TO_TOOL[intent],
                                     **_tool_args(query))).data
            seasons_map = None
            if intent is VERDICT and "error" not in data:
                seasons_map = await fetch_field_map(fleet, args["field_name"], None)
            out.append((key, query, data, seasons_map))
            return data

        # Each server reads the farm's files on its first question: all at once.
        await asyncio.gather(*(
            fleet.call(_INTENT_TO_SERVER[q.intent], _INTENT_TO_TOOL[q.intent], **_tool_args(q))
            for q in (QueryObject(intent=QueryIntent.WHICH_FIELDS_MADE_MONEY, seasons=seasons),
                      QueryObject(intent=QueryIntent.SEASON_WEATHER, season=seasons[-1]),
                      *(QueryObject(intent=i, field_name="any", season=seasons[-1])
                        for i in FIELD_AND_SEASON[1:]))))

        ranked = await ask(QueryIntent.WHICH_FIELDS_MADE_MONEY, seasons=seasons)
        names = [r["display_name"] for r in ranked["results"]]
        await ask(QueryIntent.WHICH_FIELDS_MADE_MONEY, seasons=[seasons[2]])
        await ask(QueryIntent.UNPROFITABLE_ZONES_IN_PROFITABLE_FIELDS)
        for season in seasons:
            await ask(QueryIntent.SEASON_WEATHER, season=season)
        for name in names:
            for intent in ONE_FIELD:
                await ask(intent, field_name=name)
            for intent in FIELD_AND_SEASON:
                await ask(intent, field_name=name, season=seasons[-2])
    return out


@pytest.fixture(scope="module")
def answers():
    if not all((f.data_dir / "ground_truth.json").is_file() and f.confirm_store.is_file()
               for f in FARMS.values()):
        pytest.skip("generate and ingest the example farms first (docs/DEVELOPER.md)")

    async def every_farm():
        return await asyncio.gather(*(_farm_answers(key) for key in FARMS))

    return [a for farm in asyncio.run(every_farm()) for a in farm]


def _numbers(text: str) -> set[float]:
    return {float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def test_every_headline_agrees_with_its_sentence(answers):
    said = {}
    for farm, query, data, _ in answers:
        head, where = headline(query.intent, data), (farm, query.intent.value, query.field_name)
        if "error" in data:
            assert head is None, where
            continue
        assert head and len(head) <= 40, (where, head)
        lead = template_answer("", data)
        said.setdefault(query.intent, set()).add(re.sub(r"[\d.,]+", "#", head))
        for words, sentence in (
            ("Bad field, not a bad year", "was a bad field, not a bad year"),
            ("not a bad field", "had a bad year, not a bad field"),
            ("Made money every season", "lost money in none of its"),
            ("Lost money in", "lost money in"),
            ("No field made money", "None of the"),
            ("No part of it lost money", "none of its measurable zones lost money"),
            ("The totals agree", "the totals agree within tolerance"),
            ("The totals don\u2019t agree", "the totals do not agree"),
            ("a gap", "has a gap"),
            ("The costs look right", "is in line with its as-applied records"),
            ("less rain than average", "below the"),
            ("more rain than average", "above the"),
            ("No weeding robot ran here", "No weeding robot ran on"),
        ):
            if words in head:
                assert sentence in lead, (where, head, lead)
        # Every number in the headline is a number in the sentence (acres
        # rounded), except the two that count what the sentence lists.
        if query.intent is QueryIntent.WHICH_FIELDS_MADE_MONEY:
            assert _numbers(head) <= {float(data["num_fields_made_money"])}, (where, head)
        elif query.intent is QueryIntent.APPLIED_INPUTS:
            assert _numbers(head) <= {float(lead.count(" at "))}, (where, head, lead)
        else:
            near = _numbers(lead) | {round(n) for n in _numbers(lead)}
            assert _numbers(head) <= near, (where, head, lead)
    # Every kind of question was really asked, and got an answer.
    # ("Why was it a bad year?" is the same lookup as "bad field or bad year?".)
    asked = set(_INTENT_TO_TOOL) - {QueryIntent.RESOLVE_FIELD_NAME, QueryIntent.EXPLAIN_SHORTFALL}
    assert set(said) == asked


def test_every_bar_is_the_fields_own_season(answers):
    drawn = 0
    for farm, query, data, field_map in answers:
        if field_map is None or not field_map.get("selected"):
            continue
        drawn += 1
        html = picture_html(query.intent, data, field_map)
        evidence, where = data["evidence"], (farm, query.field_name)
        values = _hover_values(html)
        assert len(values) == evidence["num_seasons"], where
        losses = evidence.get("num_loss_seasons", len(evidence.get("seasons_with_loss") or ()))
        assert sum(v < 0 for v in values.values()) == losses, where
        if "median_profit_per_acre" in evidence:  # a bad field's answer gives none
            assert abs(median(values.values()) - evidence["median_profit_per_acre"]) <= 1, where
        # The numbers written on the picture are the bars' own, none left out.
        shown = _visible(html)
        for season, value in values.items():
            assert f"${abs(value):,}" in shown, (where, season)
        red = {s for s, is_red in _bars(html).items() if is_red}
        want = {"bad_year": evidence.get("outlier_seasons"),
                "bad_field": evidence.get("seasons_with_loss")}.get(data["verdict"]) or []
        assert red == set(want), where
    assert drawn >= 25
