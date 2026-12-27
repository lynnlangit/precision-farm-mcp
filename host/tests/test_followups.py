"""Model-free tests for follow-up questions (farm_host.followups): what a
follow-up carries forward, the "Showing:" label, and the suggested next
questions. No Ollama and no MCP servers. Payloads mirror seed-42 results."""

from __future__ import annotations

from farm_host.cli import AnswerResult
from farm_host.followups import (
    MAX_SUGGESTIONS,
    next_context,
    resolved_label,
    suggest_followups,
)
from farm_model.query_schema import FollowUpContext, QueryIntent, QueryObject

EAST_80 = {
    "verdict": "bad_year",
    "evidence": {"outlier_seasons": [2020], "median_profit_per_acre": 68.19},
    "field_name": "East 80",
}
YIELD_HQ = {"field_name": "Home Quarter", "season": 2019, "totals_discrepancy": True}
COST_RIVERSIDE = {
    "results": [
        {"field_name": "Sheyenne Bottom", "season": 2022, "line_item": "seed"},
        {"field_name": "Sheyenne Bottom", "season": 2022, "line_item": "fertilizer"},
    ]
}


def _ok(intent, payload, **query) -> AnswerResult:
    q = QueryObject(intent=intent, **query)
    args = {k: v for k, v in query.items() if k in ("field_name", "raw_name", "season", "seasons")}
    return AnswerResult(text="x", ok=True, query=q, tool_args=args, payload=payload)


def test_context_comes_from_the_verified_record_name():
    # The farmer typed lower case; the record spelling is what's carried.
    r = _ok(QueryIntent.YIELD_RECONCILIATION, YIELD_HQ, field_name="home quarter", season=2019)
    ctx = next_context(r, None)
    assert ctx == FollowUpContext(
        field_name="Home Quarter", season=2019, intent=QueryIntent.YIELD_RECONCILIATION
    )


def test_resolved_alias_is_carried_as_the_canonical_name():
    r = _ok(
        QueryIntent.RESOLVE_FIELD_NAME,
        {"canonical_boundary_name": "N 80", "method": "alias"},
        raw_name="north eighty",
        season=2017,
    )
    assert next_context(r, None).field_name == "N 80"


def test_a_refusal_never_moves_the_context():
    before = FollowUpContext(
        field_name="East 80", season=2020, intent=QueryIntent.ZONE_PROFITABILITY
    )
    refused = AnswerResult(text="no", ok=False, refusal_kind="out_of_scope")
    assert next_context(refused, before) is before
    tool_refused = AnswerResult(
        text="no",
        ok=False,
        query=QueryObject(intent=QueryIntent.ZONE_PROFITABILITY, field_name="X", season=2020),
        refusal_kind="tool_refused",
    )
    assert next_context(tool_refused, before) is before


def test_context_keeps_the_season_when_the_new_question_has_none():
    before = FollowUpContext(field_name="Sheyenne Bottom", season=2022)
    r = _ok(QueryIntent.BAD_FIELD_OR_BAD_YEAR, EAST_80, field_name="East 80")
    ctx = next_context(r, before)
    assert (ctx.field_name, ctx.season, ctx.intent) == (
        "East 80", 2022, QueryIntent.BAD_FIELD_OR_BAD_YEAR
    )


def test_context_never_holds_numbers_from_the_answer():
    r = _ok(QueryIntent.BAD_FIELD_OR_BAD_YEAR, EAST_80, field_name="East 80")
    assert set(next_context(r, None).model_dump()) == {"field_name", "season", "intent"}


def test_resolved_labels():
    assert resolved_label(
        _ok(QueryIntent.YIELD_RECONCILIATION, YIELD_HQ, field_name="Home Quarter", season=2019)
    ) == "Home Quarter · 2019 · yield monitor vs scale tickets"
    assert resolved_label(
        _ok(QueryIntent.WHICH_FIELDS_MADE_MONEY, {"results": []},
            seasons=[2021, 2022, 2023, 2024, 2025])
    ) == "2021–2025 · which fields made money"
    assert resolved_label(
        _ok(QueryIntent.BAD_FIELD_OR_BAD_YEAR, EAST_80, field_name="East 80")
    ) == "East 80 · every season on record · bad field or bad year"
    assert resolved_label(AnswerResult(text="x", ok=False)) is None


def test_suggestions_after_a_bad_year():
    s = suggest_followups(_ok(QueryIntent.BAD_FIELD_OR_BAD_YEAR, EAST_80, field_name="East 80"))
    assert s == [
        "Why was East 80 a bad year?",
        "Do the yield monitor and scale tickets agree on East 80 in 2020?",
        "Is any part of East 80 losing money in 2025?",
    ]


def test_suggestions_after_a_cost_check_compare_years():
    s = suggest_followups(
        _ok(QueryIntent.COST_RECONCILIATION, COST_RIVERSIDE, field_name="Sheyenne Bottom", season=2023)
    )
    assert s[0] == "Does the seed cost on Sheyenne Bottom in 2022 look right?"
    assert "Is any part of Sheyenne Bottom losing money in 2023?" in s


def test_suggestions_never_offer_a_season_without_as_applied_logs():
    # 2022 is the oldest as-applied season, so no "2021" cost suggestion.
    s = suggest_followups(
        _ok(QueryIntent.COST_RECONCILIATION, COST_RIVERSIDE, field_name="Sheyenne Bottom", season=2022)
    )
    assert not any("2021" in q for q in s)


def test_suggestions_after_ranking_name_the_extremes():
    payload = {"results": [{"display_name": "East 80"}, {"display_name": "Marginal Eighty"}]}
    s = suggest_followups(
        _ok(QueryIntent.WHICH_FIELDS_MADE_MONEY, payload, seasons=[2019, 2020])
    )
    assert s == [
        "Was Marginal Eighty a bad field or just a bad year?",
        "Was East 80 a bad field or just a bad year?",
        "Which fields made money in the last five years?",
    ]


def test_every_suggestion_names_its_field_and_season():
    # Fully spelled out, so a suggestion never depends on the carried context.
    for r in (
        _ok(QueryIntent.YIELD_RECONCILIATION, YIELD_HQ, field_name="Home Quarter", season=2019),
        _ok(QueryIntent.COST_RECONCILIATION, COST_RIVERSIDE, field_name="Sheyenne Bottom", season=2023),
        _ok(QueryIntent.ZONE_PROFITABILITY, {"field_name": "Section Corner"},
            field_name="Section Corner", season=2024),
    ):
        s = suggest_followups(r)
        assert 2 <= len(s) <= MAX_SUGGESTIONS
        for q in s:
            assert any(name in q for name in ("Home Quarter", "Sheyenne Bottom", "Section Corner")), q


def test_no_suggestions_after_a_refusal():
    assert suggest_followups(AnswerResult(text="no", ok=False)) == []


# -- weather, soil and as-applied question types -----------------------------

WEATHER_2018 = {"season": 2018, "total_precip_mm": 172.6}
APPLIED_COULEE = {"field_name": "Coulee Field", "season": 2023, "logged": True, "applied_inputs": []}
N_SECTION = {
    "field_name": "Section Corner",
    "nitrogen_by_season": [{"season": 2022}, {"season": 2025}],
}


def test_labels_for_the_new_question_types():
    assert resolved_label(
        _ok(QueryIntent.SEASON_WEATHER, WEATHER_2018, season=2018)
    ) == "2018 · season rain and heat"
    assert resolved_label(
        _ok(QueryIntent.NITROGEN_HISTORY, N_SECTION, field_name="Section Corner")
    ) == "Section Corner · every logged season · nitrogen across seasons"


def test_suggestions_after_weather_soil_and_inputs():
    assert suggest_followups(_ok(QueryIntent.SEASON_WEATHER, WEATHER_2018, season=2018)) == [
        "How dry was 2017?",
        "Which fields made money in 2018?",
    ]
    s = suggest_followups(
        _ok(QueryIntent.APPLIED_INPUTS, APPLIED_COULEE, field_name="Coulee Field", season=2023)
    )
    assert s == [
        "Does the seed cost on Coulee Field in 2023 look right?",
        "Did I put the same nitrogen on Coulee Field every year?",
        "How dry was 2023?",
    ]
    # No log that season: don't offer a cost check that would find nothing.
    unlogged = {**APPLIED_COULEE, "season": 2019, "logged": False}
    s = suggest_followups(
        _ok(QueryIntent.APPLIED_INPUTS, unlogged, field_name="Coulee Field", season=2019)
    )
    assert not any("seed cost" in q for q in s)
    assert suggest_followups(
        _ok(QueryIntent.NITROGEN_HISTORY, N_SECTION, field_name="Section Corner")
    )[0] == "What did I put on Section Corner in 2025?"
    assert suggest_followups(
        _ok(QueryIntent.FIELD_SOIL, {"field_name": "Coulee Field", "awc_in": 6.93},
            field_name="Coulee Field")
    )[0] == "Did I put the same nitrogen on Coulee Field every year?"


# --- What a click on the web app's farm map asks ------------------------------

from farm_host.followups import map_question  # noqa: E402


def _ctx(intent, field="Coulee Field", season=None):
    return FollowUpContext(field_name=field, season=season, intent=intent)


def test_a_field_click_asks_the_same_question_about_the_clicked_field():
    ctx = _ctx(QueryIntent.APPLIED_INPUTS, season=2023)
    assert map_question(ctx, "Elevator Forty-Depot Forty") == (
        "What did I put on Elevator Forty-Depot Forty in 2023?"
    )
    assert map_question(_ctx(QueryIntent.NITROGEN_HISTORY), "East 80") == (
        "Did I put the same nitrogen on East 80 every year?"
    )
    assert map_question(_ctx(QueryIntent.YIELD_RECONCILIATION, season=2019), "N 80") == (
        "Do the yield monitor and scale tickets agree on N 80 in 2019?"
    )
    assert map_question(_ctx(QueryIntent.FIELD_SOIL), "West 120") == (
        "How much water does West 120's soil hold?"
    )


def test_no_context_or_a_whole_farm_question_falls_back_to_bad_field_or_bad_year():
    bad = "Was East 80 a bad field or just a bad year?"
    assert map_question(None, "East 80") == bad
    assert map_question(_ctx(QueryIntent.WHICH_FIELDS_MADE_MONEY, field=None), "East 80") == bad
    assert map_question(_ctx(QueryIntent.SEASON_WEATHER, field=None, season=2018), "East 80") == bad


def test_a_year_click_asks_the_same_question_about_that_year():
    ctx = _ctx(QueryIntent.APPLIED_INPUTS, season=2023)
    assert map_question(ctx, "Coulee Field", 2024) == "What did I put on Coulee Field in 2024?"
    # No as-applied log that year: a question every season can answer instead.
    assert map_question(ctx, "Coulee Field", 2018) == (
        "Do the yield monitor and scale tickets agree on Coulee Field in 2018?"
    )
    bad = _ctx(QueryIntent.BAD_FIELD_OR_BAD_YEAR)
    assert map_question(bad, "Coulee Field", 2024) == "Is any part of Coulee Field losing money in 2024?"
    assert map_question(bad, "Coulee Field", 2017) == (
        "Do the yield monitor and scale tickets agree on Coulee Field in 2017?"
    )


def test_weeding_robot_label_suggestions_and_map_click():
    payload = {"field_name": "West 120", "herbicide_by_season": [{"season": 2025}],
               "robot_seasons": [2025]}
    r = _ok(QueryIntent.HERBICIDE_HISTORY, payload, field_name="West 120")
    assert resolved_label(r) == "West 120 · every logged season · herbicide and the weeding robot"
    assert suggest_followups(r) == [
        "What did I put on West 120 in 2025?",
        "Did I put the same nitrogen on West 120 every year?",
        "Was West 120 a bad field or just a bad year?",
    ]
    ctx = next_context(r, None)
    assert map_question(ctx, "Coulee Field") == "Did the robot cut my herbicide use on Coulee Field?"


def test_the_map_shows_the_field_a_name_refers_to():
    from farm_host.cli import _map_target

    query = QueryObject(intent=QueryIntent.RESOLVE_FIELD_NAME, raw_name="north eighty", season=2017)
    assert _map_target(query, {"canonical_boundary_name": "N 80"}) == ("N 80", 2017)
    named = QueryObject(intent=QueryIntent.FIELD_SOIL, field_name="East 80")
    assert _map_target(named, {}) == ("East 80", None)
