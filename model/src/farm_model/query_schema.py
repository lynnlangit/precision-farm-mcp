"""The one schema Gemma's query-parsing job is constrained to. Every intent
maps 1:1 to a host/MCP tool -- the model can only ever
select from this fixed menu and fill in its parameters, never invent a new
kind of question or compute an answer itself.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, model_validator


class QueryIntent(str, Enum):
    WHICH_FIELDS_MADE_MONEY = "which_fields_made_money"
    BAD_FIELD_OR_BAD_YEAR = "bad_field_or_bad_year"
    EXPLAIN_SHORTFALL = "explain_shortfall"
    ZONE_PROFITABILITY = "zone_profitability"
    UNPROFITABLE_ZONES_IN_PROFITABLE_FIELDS = "unprofitable_zones_in_profitable_fields"
    RESOLVE_FIELD_NAME = "resolve_field_name"
    YIELD_RECONCILIATION = "yield_reconciliation"
    COST_RECONCILIATION = "cost_reconciliation"
    SEASON_WEATHER = "season_weather"
    FIELD_SOIL = "field_soil"
    APPLIED_INPUTS = "applied_inputs"
    NITROGEN_HISTORY = "nitrogen_history"
    HERBICIDE_HISTORY = "herbicide_history"
    UNRECOGNIZED = "unrecognized"


# which_fields_made_money accepts EITHER seasons (explicit years) OR
# season_count_from_latest (a relative window like "last five years") -- not
# both required. Resolving "last five years" into concrete years is a
# deterministic computation against the known season range (see
# resolve_relative_seasons below), never the model's own arithmetic: a small
# model asked to compute the window itself gets it wrong just as often as
# right (verified empirically -- gemma3:4b returned five *arbitrary* years
# for "last five years" rather than the five most recent), and the spec is
# explicit that choosing which seasons are included is not the model's call.
REQUIRED_FIELDS: dict[QueryIntent, tuple[str, ...]] = {
    QueryIntent.WHICH_FIELDS_MADE_MONEY: (),
    QueryIntent.BAD_FIELD_OR_BAD_YEAR: ("field_name",),
    QueryIntent.EXPLAIN_SHORTFALL: ("field_name",),
    QueryIntent.ZONE_PROFITABILITY: ("field_name", "season"),
    QueryIntent.UNPROFITABLE_ZONES_IN_PROFITABLE_FIELDS: (),
    QueryIntent.RESOLVE_FIELD_NAME: ("raw_name", "season"),
    QueryIntent.YIELD_RECONCILIATION: ("field_name", "season"),
    QueryIntent.COST_RECONCILIATION: ("field_name", "season"),
    QueryIntent.SEASON_WEATHER: ("season",),
    QueryIntent.FIELD_SOIL: ("field_name",),
    QueryIntent.APPLIED_INPUTS: ("field_name", "season"),
    QueryIntent.NITROGEN_HISTORY: ("field_name",),
    QueryIntent.HERBICIDE_HISTORY: ("field_name",),
    QueryIntent.UNRECOGNIZED: (),
}


class QueryObject(BaseModel):
    """Structured form of a farmer's question. Every field beyond `intent` is
    optional at the JSON-schema level (small models handle a flat optional
    schema far more reliably than a discriminated union), but validated as
    required per-intent here -- an intent missing its required parameter is
    rejected, not guessed at.
    """

    intent: QueryIntent
    field_name: str | None = None
    raw_name: str | None = None
    season: int | None = None
    seasons: list[int] | None = None
    season_count_from_latest: int | None = None

    @model_validator(mode="after")
    def _check_required_fields_for_intent(self) -> QueryObject:
        missing = [f for f in REQUIRED_FIELDS[self.intent] if getattr(self, f) in (None, [])]
        if missing:
            raise ValueError(
                f"intent {self.intent.value!r} requires {missing}, but they were not provided"
            )
        if self.intent == QueryIntent.WHICH_FIELDS_MADE_MONEY:
            if not self.seasons and not self.season_count_from_latest:
                raise ValueError(
                    "which_fields_made_money requires either 'seasons' (explicit years) "
                    "or 'season_count_from_latest' (a relative window)"
                )
        return self


def resolve_relative_seasons(query: QueryObject, known_seasons: list[int]) -> list[int]:
    """Deterministically turn season_count_from_latest into a concrete season
    list, using the host's own known season range -- never the model's guess.
    Explicit `seasons` pass through unchanged.
    """
    if query.seasons:
        return query.seasons
    if query.season_count_from_latest:
        n = max(1, min(query.season_count_from_latest, len(known_seasons)))
        return sorted(known_seasons)[-n:]
    return list(known_seasons)


class FollowUpContext(BaseModel):
    """The light context a follow-up question carries: the field, season and
    question type of the last answered question -- never the chat history.
    A small model gets worse with long histories, and an earlier answer's
    numbers must never leak into the next one, so nothing else is kept.

    Built by the host from the last *verified* answer (see
    farm_host.followups.next_context), never from model output alone.
    """

    field_name: str | None = None
    season: int | None = None
    intent: QueryIntent | None = None

    def is_empty(self) -> bool:
        return self.field_name is None and self.season is None and self.intent is None

    def prompt_block(self) -> str:
        """The few lines added to the parser's system prompt for a follow-up."""
        lines = []
        if self.field_name is not None:
            lines.append(f'- field: "{self.field_name}"')
        if self.season is not None:
            lines.append(f"- season: {self.season}")
        if self.intent is not None:
            lines.append(f"- question type: {self.intent.value}")
        return "\n".join(lines)
