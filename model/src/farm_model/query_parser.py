"""Job 1 of Gemma's two jobs: turn a natural-language question into a
QueryObject. Generation is constrained to QueryObject's JSON schema at decode
time (Ollama's structured-output support), then re-validated with Pydantic,
then checked against the known season range -- three independent gates
before anything reaches the host. Anything that doesn't clear all three comes
back as a ParseFailure, never a best-effort guess.

The model never resolves a field name itself -- it passes through whatever
string the farmer used (however misspelled or drifted) and leaves resolving
it to the host's alias table (field-registry). That's a structural choice,
not an instruction: this module has no import of, or access to, the alias
table at all.
"""

from __future__ import annotations

import dataclasses
import json
import re
from typing import Literal

import ollama
from pydantic import ValidationError

from .ollama_settings import KEEP_ALIVE, record
from .query_schema import FollowUpContext, QueryIntent, QueryObject, resolve_relative_seasons

# Distinguishes "Ollama/the model itself isn't in a working state" from
# "the model ran fine and the question just doesn't map to anything v1
# answers" -- host/src/farm_host/cli.py uses this to give the farmer an
# actionable, correctly-targeted message instead of one generic refusal for
# both. "model_unreachable" covers both a dead Ollama daemon (ConnectionError)
# and a not-pulled model (ollama.ResponseError) -- from the farmer's side
# both are "something about the environment isn't ready", not "reword your
# question".
#
# "unresolved_followup": a follow-up's field or season came from neither the
# new question nor the carried context (or a year the farmer named was
# dropped) -- refuse rather than answer what may be the wrong question.
#
# "season_not_named": the same rule for a first question -- the lookup needs
# one season and the model supplied a year the farmer never wrote.
ParseFailureKind = Literal[
    "model_unreachable",
    "invalid_output",
    "out_of_range",
    "out_of_scope",
    "unresolved_followup",
    "season_not_named",
]

DEFAULT_MODEL = "gemma3:4b"

_SYSTEM_PROMPT_TEMPLATE = """You turn a farmer's question about their own field \
records into a QueryObject. You do not answer the question -- you only select \
which lookup to run and its parameters. You never compute or state a number, \
and you never compute which years a phrase like "last five years" means.

Known seasons: {known_seasons}

Choose exactly one intent:
- which_fields_made_money: ranks every field by total profit. If the farmer \
named specific years (e.g. "2019 and 2020", "in 2022"), put exactly those \
numbers in "seasons" -- never season_count_from_latest for named years. If \
the farmer used a relative phrase instead ("last five years", "last \
season", "the past three seasons"), put ONLY the count in \
"season_count_from_latest" (5, 1, or 3) -- do NOT pick which years yourself. \
If neither is stated, leave both empty.
  Example: "how did 2019 and 2020 compare" -> seasons=[2019, 2020].
  Example: "last three years" -> season_count_from_latest=3, seasons=null.
- bad_field_or_bad_year: classifies one field's profit history. The phrasing \
"was X a bad field or a bad year" / "was X a bad field or just a bad year" \
is ALWAYS this intent, never explain_shortfall, even though it contains the \
words "bad year". Requires "field_name" exactly as the farmer said it.
- resolve_field_name: looks up what a name meant in a specific season. \
Requires "raw_name" and "season".
- yield_reconciliation: compares yield monitor vs scale ticket totals for \
one field/season. Requires "field_name" and "season".
- cost_reconciliation: compares ledger costs vs as-applied-derived costs for \
one field/season. Requires "field_name" and "season". A question asking \
whether a cost line item (seed, fertilizer, chemical, fuel, cash rent) \
"looks right", "is correct", "seems off" or "seems high/low" for a field and \
season is ALWAYS this intent, never bad_field_or_bad_year, even though it \
names a field.
  Example: "Does the seed cost on Sheyenne Bottom in 2022 look right?" -> \
field_name="Sheyenne Bottom", season=2022.
  Example: "Is the fertilizer cost for East 80 in 2019 correct?" -> \
field_name="East 80", season=2019.
  Example: "The chemical cost on Home Quarter in 2021 seems off" -> \
field_name="Home Quarter", season=2021.
- explain_shortfall: only for a question starting with "why" or "what \
caused", e.g. "why was X a bad year". Requires "field_name" exactly as the \
farmer said it.
- zone_profitability: asks about PART of one named field, e.g. "which part \
of X is losing money", "is any part of X unprofitable". Requires \
"field_name" and "season".
- unprofitable_zones_in_profitable_fields: asks about the WHOLE farm, no \
field named, e.g. "what share of acres are losing money in otherwise good \
fields". Requires nothing.
- season_weather: how much rain fell or how hot it was in one season, e.g. \
"how dry was 2018", "what was the weather like in 2021", "how much rain did \
we get in 2024". Requires "season". No field -- weather is farm-wide.
- field_soil: how much water a field's soil holds (water-holding capacity, \
AWC), e.g. "how much water does Coulee Field's soil hold". Requires \
"field_name". No season -- soil doesn't change by year.
- applied_inputs: what was applied (seed, fertilizer, nitrogen, herbicide \
rates) on one field in one season, e.g. "what did I put on Coulee Field in \
2023", "what was applied on Section Corner in 2024". Requires "field_name" \
and "season". A question about the COST of an input is cost_reconciliation \
instead.
- nitrogen_history: compares nitrogen rates on one field across years, e.g. \
"did I put the same nitrogen on Coulee Field every year", "how has my N rate \
on Home Quarter changed". Requires "field_name"; no season.
- herbicide_history: herbicide or spraying on one field across years, \
including the weeding robot, e.g. "did the robot cut my herbicide use on \
West 120", "how much herbicide did I use on Coulee Field", "did the weeding \
robot spray less than the sprayer on West 120". Requires "field_name"; no \
season. Any question about the robot or weeding is this type.
- unrecognized: the question asks for something else entirely -- a \
prediction, a recommendation, a yield forecast, a prescription map, anything \
not a lookup against past records. Use this rather than forcing a fit.

Only use "field_name" you'll see the farmer mention -- never invent or correct
a spelling.
"""

# Appended only for a follow-up. Deliberately just the last question's field,
# season and type -- never earlier answers or their numbers.
_FOLLOW_UP_TEMPLATE = """
This question follows an earlier one. The earlier question was about:
{context}
If this question leaves out the field, the season, or what kind of lookup it \
is (e.g. "what about East 80?", "and in 2023?", "why?"), take the missing \
part from the earlier question. If it names a different field or year, use \
the new one exactly as the farmer said it. Never take a number from the \
earlier question other than its season.
"""

# Years written in the question, e.g. "2023" -- compared against the parsed
# query so a follow-up can't silently keep the earlier season.
_YEAR = re.compile(r"\b(19|20)\d{2}\b")


def _named_years(question: str) -> set[int]:
    return {int(m.group(0)) for m in _YEAR.finditer(question)}


# A relative window written in the question: "last five years", "the past 3
# seasons", "last year". Read here, in code, like the named years above, so
# the window doesn't depend on the model filling season_count_from_latest:
# gemma3:4b returns {"seasons": []} for "Which fields made money in the last
# five years?" (temperature 0, every time), which failed validation and was
# refused -- one of the app's own example questions.
_COUNT_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "a couple of": 2, "couple of": 2, "a few": 3,
}
_WINDOW = re.compile(
    r"\b(?:last|past|previous|recent)\s+(?:(\d{1,2}|" + "|".join(_COUNT_WORDS) + r")\s+)?"
    r"(years?|seasons?|harvests?|crops?)\b"
)


def _fill_stated_window(question: str, raw_output: str) -> str:
    """which_fields_made_money with no years and no count, for a question
    that states a window ("last five years"): put the question's own count
    in, so it's answered rather than refused. A question with no window at
    all is left alone and still refused (the schema requires one)."""
    try:
        data = json.loads(raw_output)
    except ValueError:
        return raw_output
    if (
        not isinstance(data, dict)
        or data.get("intent") != QueryIntent.WHICH_FIELDS_MADE_MONEY.value
        or data.get("seasons")
        or data.get("season_count_from_latest")
    ):
        return raw_output
    window = _relative_window(question)
    if window is None:
        return raw_output
    return json.dumps({**data, "seasons": None, "season_count_from_latest": window})


def _relative_window(question: str) -> int | None:
    """The number of latest seasons a relative phrase asks about, or None.
    "last year" / "last season" is 1; "last years" with no number isn't a
    window."""
    m = _WINDOW.search(question.lower())
    if m is None:
        return None
    count, unit = m.group(1), m.group(2)
    if count is None:
        return 1 if not unit.endswith("s") else None
    n = int(count) if count.isdigit() else _COUNT_WORDS[count]
    return n if n > 0 else None


def _normalize(text: str) -> str:
    return " ".join(re.sub(r"[\"'“”‘’?.,!]", " ", text.lower()).split())


def _check_follow_up(
    question: str, query: QueryObject, context: FollowUpContext, known_seasons: list[int]
) -> str | None:
    """Code-level check that a follow-up's parameters came from somewhere real.

    Every field name and season in the parsed query must either appear in
    the new question or equal the carried context; and every known year the
    farmer wrote in the new question must actually be used. Returns the
    reason to refuse, or None. This is a check on the model, not a prompt
    instruction to it.
    """
    q = _normalize(question)
    for name in (query.field_name, query.raw_name):
        if name is None:
            continue
        in_question = _normalize(name) in q
        from_context = context.field_name is not None and _normalize(name) == _normalize(
            context.field_name
        )
        if not (in_question or from_context):
            return f"the field {name!r} is neither in this question nor the earlier one"

    named_years = _named_years(question) & set(known_seasons)
    # Checked before a relative window ("last five years") is resolved, so
    # season_count_from_latest leaves `used` empty here -- that resolution is
    # done in code against the known range, never by the model.
    used = set(query.seasons or []) | ({query.season} if query.season else set())
    for season in used:
        if season not in named_years and season != context.season:
            return f"the season {season} is neither in this question nor the earlier one"
    takes_seasons = query.intent in (
        QueryIntent.WHICH_FIELDS_MADE_MONEY,
        QueryIntent.ZONE_PROFITABILITY,
        QueryIntent.RESOLVE_FIELD_NAME,
        QueryIntent.YIELD_RECONCILIATION,
        QueryIntent.COST_RECONCILIATION,
        QueryIntent.SEASON_WEATHER,
        QueryIntent.APPLIED_INPUTS,
    )
    dropped = sorted(named_years - used)
    if takes_seasons and dropped:
        return f"the question names {dropped}, but the lookup would have used {sorted(used)}"
    return None


# A field name is never just a number. "-5.16" or "2020" in field_name /
# raw_name means the model mistook a number from the question (often a value
# from a previous answer) for a field -- refuse in code rather than trusting a
# prompt instruction. Names that merely contain digits ("East 80",
# "Township Rd 12") are unaffected.
_NUMERIC_NAME = re.compile(r"^\s*[+-]?(\d+(\.\d*)?|\.\d+)\s*$")

NUMERIC_NAME_REASON = (
    "that looks like a number, not a field name -- I can look up records, "
    "but I can't explain terms or numbers yet"
)


def _is_numeric_name(name: str | None) -> bool:
    return name is not None and bool(_NUMERIC_NAME.match(name))


def _keep_only_named_seasons(
    question: str, query: QueryObject, context: FollowUpContext | None
) -> QueryObject:
    """which_fields_made_money: keep the model's `seasons` only if the farmer
    wrote every one of those years (or, for a follow-up, it is the carried
    season). Otherwise the model picked the years itself -- e.g. "last five
    years" -> [2019..2023] -- so drop them and leave a count for
    resolve_relative_seasons to turn into the latest N known seasons.
    """
    if not query.seasons:
        return query
    allowed = _named_years(question)
    if context is not None and context.season is not None:
        allowed.add(context.season)
    if set(query.seasons) <= allowed:
        return query
    count = query.season_count_from_latest or _relative_window(question) or len(query.seasons)
    return query.model_copy(update={"seasons": None, "season_count_from_latest": count})


@dataclasses.dataclass(frozen=True)
class ParseFailure:
    raw_question: str
    reason: str
    kind: ParseFailureKind
    raw_model_output: str | None = None


def parse_question(
    question: str,
    known_seasons: list[int],
    model: str = DEFAULT_MODEL,
    context: FollowUpContext | None = None,
) -> QueryObject | ParseFailure:
    schema = QueryObject.model_json_schema()
    system_prompt = _SYSTEM_PROMPT_TEMPLATE.format(known_seasons=known_seasons)
    if context is not None and context.is_empty():
        context = None
    if context is not None:
        system_prompt += _FOLLOW_UP_TEMPLATE.format(context=context.prompt_block())

    try:
        response = ollama.chat(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": question},
            ],
            format=schema,
            options={"temperature": 0},
            keep_alive=KEEP_ALIVE,
        )
        record("parse", response)
    except (ConnectionError, ollama.ResponseError) as e:
        # Ollama isn't running, or the model isn't pulled -- an environment
        # problem, not a question the farmer needs to reword.
        return ParseFailure(
            raw_question=question, reason=f"model call failed: {e}", kind="model_unreachable"
        )
    except Exception as e:  # noqa: BLE001 -- any other transport/model failure is still unreachable
        return ParseFailure(
            raw_question=question, reason=f"model call failed: {e}", kind="model_unreachable"
        )

    raw_output = response.message.content or ""
    try:
        query = QueryObject.model_validate_json(_fill_stated_window(question, raw_output))
    except (ValidationError, ValueError) as e:
        return ParseFailure(
            raw_question=question, reason=str(e), kind="invalid_output", raw_model_output=raw_output
        )

    if query.intent == QueryIntent.UNRECOGNIZED:
        return ParseFailure(
            raw_question=question,
            reason="question is out of scope for v1 (retrospective lookups only)",
            kind="out_of_scope",
            raw_model_output=raw_output,
        )

    if _is_numeric_name(query.field_name) or _is_numeric_name(query.raw_name):
        return ParseFailure(
            raw_question=question,
            reason=NUMERIC_NAME_REASON,
            kind="out_of_scope",
            raw_model_output=raw_output,
        )

    if query.intent == QueryIntent.WHICH_FIELDS_MADE_MONEY:
        query = _keep_only_named_seasons(question, query, context)

    # A first question's single season must be written in it. (A follow-up's
    # may come from the carried context; _check_follow_up handles that.)
    if context is None and query.season is not None and query.season not in _named_years(question):
        return ParseFailure(
            raw_question=question,
            reason=f"the question doesn't name a year; {query.season} came from the model",
            kind="season_not_named",
            raw_model_output=raw_output,
        )

    all_seasons_in_query = (query.seasons or []) + ([query.season] if query.season else [])
    out_of_range_seasons = [s for s in all_seasons_in_query if s not in known_seasons]
    if out_of_range_seasons:
        return ParseFailure(
            raw_question=question,
            reason=f"season(s) {out_of_range_seasons} are outside the known range {known_seasons}",
            kind="out_of_range",
            raw_model_output=raw_output,
        )

    if context is not None:
        reason = _check_follow_up(question, query, context, known_seasons)
        if reason:
            return ParseFailure(
                raw_question=question,
                reason=reason,
                kind="unresolved_followup",
                raw_model_output=raw_output,
            )

    if query.intent == QueryIntent.WHICH_FIELDS_MADE_MONEY:
        # Deterministic resolution, not the model's arithmetic: turn a
        # relative window (or no window at all) into concrete years here,
        # in plain Python, against the host's own known season range.
        query = query.model_copy(
            update={"seasons": resolve_relative_seasons(query, known_seasons)}
        )

    return query
