"""Proves the narrator's structural constraint actually holds: every number
that appears in a narration must be traceable to the payload it was given --
either a value that was literally in there, or a plain count/derived fact
(e.g. "3 fields") of something in there. A number that can't be traced is
evidence the model computed or invented something, which the design is
supposed to make impossible.
"""

from __future__ import annotations

import dataclasses
import re

# (?<!\d) stops a range separator like "2021-2025" from being read as a
# negative sign on 2025 -- a real minus is never immediately preceded by a
# digit, a range hyphen always is.
_NUMBER_RE = re.compile(r"(?<!\d)-?\$?[\d,]+\.?\d*%?")
_ROUNDING_TOLERANCE = 0.02  # 2% relative tolerance for narrated rounding ("about $27,300")


def _parse_number(token: str) -> float | None:
    cleaned = token.replace("$", "").replace(",", "").replace("%", "")
    if not cleaned or cleaned in ("-", "."):
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def extract_numbers(text: str) -> set[float]:
    numbers = set()
    for token in _NUMBER_RE.findall(text):
        value = _parse_number(token)
        if value is not None:
            numbers.add(value)
    return numbers


def _flatten_payload_numbers(payload: object, seasons_as_numbers: set[float]) -> None:
    if isinstance(payload, bool):
        return
    if isinstance(payload, (int, float)):
        seasons_as_numbers.add(float(payload))
    elif isinstance(payload, dict):
        for key, value in payload.items():
            if isinstance(key, str) and key.isdigit():
                seasons_as_numbers.add(float(key))
            _flatten_payload_numbers(value, seasons_as_numbers)
        seasons_as_numbers.add(float(len(payload)))
    elif isinstance(payload, (list, tuple)):
        for value in payload:
            _flatten_payload_numbers(value, seasons_as_numbers)
        seasons_as_numbers.add(float(len(payload)))
    elif isinstance(payload, str):
        for value in extract_numbers(payload):
            seasons_as_numbers.add(value)


def grounded_numbers(payload: object) -> set[float]:
    """Every number derivable from the payload: literal values, season years
    used as dict keys, and list/dict lengths (so "3 fields" narrating
    len(results) == 3 counts as grounded, not invented).
    """
    numbers: set[float] = set()
    _flatten_payload_numbers(payload, numbers)
    return numbers


@dataclasses.dataclass(frozen=True)
class GroundingResult:
    ungrounded_numbers: list[float]

    @property
    def is_grounded(self) -> bool:
        return not self.ungrounded_numbers


def _close(a: float, b: float) -> bool:
    return a == b or (b != 0 and abs(a - b) / abs(b) <= _ROUNDING_TOLERANCE)


def _without_provenance(payload: object) -> object:
    """Strips the snapshot-provenance subtree (data_dir/built_at/
    mapping_version/source_file_count) before grounding. This is operational
    metadata, never a fact the narrator should be citing or grounding
    against -- and built_at in particular is an ISO timestamp string, which
    grounded_numbers() would otherwise number-mine (year, hour, seconds,
    timezone offset), letting small incidental digits like "0" or "23" count
    as "grounded" by coincidence.
    """
    if isinstance(payload, dict):
        return {k: v for k, v in payload.items() if k != "provenance"}
    return payload


def check_narration_grounded_by_provenance(
    narration: str, payload: object, question: str | None = None
) -> tuple[GroundingResult, GroundingResult | None]:
    """The grounding split: grounds narrated numbers against a payload's "modeled"
    subtree (the weather attribution model's output) and everything else (measured/derived)
    separately, so farm-metrics can report two rates instead of one that blends
    fact with simulation. This is purely a reporting split -- the safety gate
    stays check_narration_grounded()'s single union-based check below, which
    already recurses into a "modeled" key like any other, unchanged.

    Returns (measured_or_derived, modeled). modeled is None when the payload
    carries no "modeled" key at all -- reported as "no modeled values
    present", not a misleading 0/0 rate.

    A number grounded in one channel is never counted against the other: a
    narration citing both a real `evidence` figure and a real `modeled`
    figure in the same sentence (a weather attribution supplementing a
    verdict) must not fail *both* channels just because each channel only
    recognizes its own numbers. Only a number grounded in *neither* channel
    -- a genuine fabrication -- counts against either one, matching
    check_narration_grounded()'s single safety-gate check below.
    """
    narration_numbers = extract_numbers(narration)

    modeled_payload = payload.get("modeled") if isinstance(payload, dict) else None
    non_modeled_payload = (
        {k: v for k, v in payload.items() if k != "modeled"}
        if isinstance(payload, dict)
        else payload
    )

    measured_or_derived_grounded = grounded_numbers(_without_provenance(non_modeled_payload))
    if question:
        measured_or_derived_grounded |= extract_numbers(question)
    modeled_grounded = grounded_numbers(modeled_payload) if modeled_payload else set()

    def _grounded_in(n: float, grounded: set[float]) -> bool:
        return any(_close(n, g) or _close(n, abs(g)) for g in grounded)

    # A number grounded in either channel is grounded, full stop -- the same
    # ungrounded set applies to both GroundingResults; only a fabrication
    # (grounded in neither) counts against either channel.
    ungrounded_numbers = [
        n
        for n in sorted(narration_numbers)
        if not _grounded_in(n, measured_or_derived_grounded) and not _grounded_in(n, modeled_grounded)
    ]
    measured_or_derived = GroundingResult(ungrounded_numbers=ungrounded_numbers)

    if not modeled_payload:
        return measured_or_derived, None

    modeled = GroundingResult(ungrounded_numbers=ungrounded_numbers)
    return measured_or_derived, modeled


# Numeric grounding alone can't catch this: a narration can cite only real
# payload numbers and still draw the *opposite* conclusion from a categorical
# verdict field. Observed for real from gemma3:4b on a loss_rate=1.0
# bad_field payload, in two different phrasings:
#   "...it appears the issue was likely due to a bad year rather than a
#   specific field problem."
#   "...Therefore, based on this evidence, it appears to have been a bad
#   year for this field."
# An exact-phrase marker list caught the first and missed the second --
# whack-a-mole against paraphrasing doesn't scale. Instead: does the
# narration conclude with the *other* category's language, unnegated? A
# correct bad_field narration may still say "not a bad year" (negated,
# fine); it should not conclude "it was a bad year" outright.
_NEGATION_CUES = ("not ", "n't ", "rather than", "instead of", "as opposed to", "isn't", "wasn't")
# Deliberately just the literal conclusion phrase, not broader descriptive
# language like "chronically" or "consistently poor" -- those describe the
# symptom and show up in narrations of *either* verdict, so treating them as
# an assertion of "bad_field" specifically let an unnegated "bad year"
# conclusion slip through in testing (the descriptive phrase earlier in the
# text satisfied "asserts_correct" and masked the contradicting conclusion).
_CATEGORY_PHRASES = {
    "bad_field": ("bad field",),
    "bad_year": ("bad year",),
}
_OTHER_CATEGORY = {"bad_field": "bad_year", "bad_year": "bad_field"}


def _mentioned_unnegated(text: str, phrases: tuple[str, ...]) -> bool:
    for phrase in phrases:
        idx = text.find(phrase)
        if idx == -1:
            continue
        window = text[max(0, idx - 40) : idx]
        if not any(cue in window for cue in _NEGATION_CUES):
            return True
    return False


def check_verdict_not_contradicted(narration: str, payload: object) -> bool:
    """True unless the narration asserts, unnegated, the category opposite
    the payload's own "verdict" field without also asserting the correct
    one. Payloads without a "verdict" key (or a verdict outside bad_field/
    bad_year) always pass.
    """
    if not isinstance(payload, dict) or "verdict" not in payload:
        return True
    verdict = payload["verdict"]
    if verdict == "consistently_profitable":
        lowered = narration.lower()
        return not any(
            p in lowered for p in ("was a bad field", "was a bad year", "lost money overall")
        )
    if verdict not in _CATEGORY_PHRASES:
        return True

    lowered = narration.lower()
    other = _OTHER_CATEGORY[verdict]
    asserts_other = _mentioned_unnegated(lowered, _CATEGORY_PHRASES[other])
    asserts_correct = _mentioned_unnegated(lowered, _CATEGORY_PHRASES[verdict])
    return not (asserts_other and not asserts_correct)


def check_narration_grounded(
    narration: str, payload: object, question: str | None = None
) -> GroundingResult:
    """question, if given, contributes its own numbers to the grounded set --
    a field name like "East 80" or "N 80" is allowed to be echoed back even
    though it isn't itself a data value in the payload. Restating the
    subject of the question is not the same as inventing a fact about it.
    """
    narration_numbers = extract_numbers(narration)
    payload_numbers = grounded_numbers(_without_provenance(payload))
    if question:
        payload_numbers |= extract_numbers(question)

    ungrounded = []
    for n in sorted(narration_numbers):
        # A payload figure of -95000 grounds a narration saying "lost 95000"
        # just as well as "-95000" -- signed-to-magnitude is a legitimate
        # restatement, not an invented number.
        if any(_close(n, p) or _close(n, abs(p)) for p in payload_numbers):
            continue
        ungrounded.append(n)

    return GroundingResult(ungrounded_numbers=ungrounded)


# --- Semantic checks -------------------------------------------
# Grounding proves every number came from the payload; it can't tell whether
# the sentence around a number is true. These checks catch the four ways a
# fully-grounded narration was still wrong in the eval run (docs/
# EVAL_QUESTIONS.md evals 2, 5, 8, 11). Each is a small pure function over
# (narration, payload) returning True when the narration passes, and each is
# deliberately narrow -- a false rejection costs a retry or the deterministic
# fallback, never a wrong answer, but a check that rejects correct narrations
# routinely would push every answer onto the fallback.

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?;])\s+")


def _sentences(text: str) -> list[str]:
    return [s for s in _SENTENCE_SPLIT_RE.split(text.lower()) if s.strip()]


def _negative_payload_magnitudes(payload: object) -> set[float]:
    out: set[float] = set()

    def walk(node: object) -> None:
        if isinstance(node, dict):
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
        elif isinstance(node, (int, float)) and not isinstance(node, bool) and node < 0:
            out.add(abs(float(node)))

    walk(_without_provenance(payload))
    return out


_GAIN_CUES = (
    "profit of", "a profit", "made money", "made a profit", "gained", "earned", "was profitable", "were profitable",
)
_LOSS_CUES = ("loss", "lost", "losing", "negative", "in the red", "unprofitable", "deficit")
_SIGNED_NEGATIVE_RE = re.compile(r"(?<![\w$])-\s?\$?\d")


def check_sign_consistency(narration: str, payload: object) -> bool:
    """Fails a sentence that pairs gain language ("a profit of", "made
    money", ...) with a negative figure -- written with a minus sign, or a
    magnitude that is negative in the payload -- unless that same sentence
    also names it as a loss. Eval 5's "Home Quarter also had a profit of
    -$5796.77" is the motivating case.
    """
    negatives = _negative_payload_magnitudes(payload)
    for sentence in _sentences(narration):
        if not any(cue in sentence for cue in _GAIN_CUES):
            continue
        if any(cue in sentence for cue in _LOSS_CUES):
            continue
        if _SIGNED_NEGATIVE_RE.search(sentence):
            return False
        for n in extract_numbers(sentence):
            if n > 0 and any(_close(n, m) for m in negatives):
                return False
    return True


_FIELD_LOSING_RE = (
    r"(is|was) (losing money|unprofitable|not profitable|operating at a loss)"
    r"|lost money"
)


def check_zone_premise(narration: str, payload: object) -> bool:
    """For a zone_profitability payload whose field_profit is positive:
    fails a narration that says the field itself is losing money, or that
    a zone's losses outweigh the field's gains. "Zone 0 of Section Corner
    is losing money" (a part of the field) still passes.
    """
    if not isinstance(payload, dict) or "zones" not in payload:
        return True
    field_profit = payload.get("field_profit")
    if not isinstance(field_profit, (int, float)) or field_profit <= 0:
        return True
    field_name = str(payload.get("field_name") or "").lower()
    lowered = narration.lower()
    if _mentioned_unnegated(lowered, ("losses outweigh", "loss outweighs", "losses exceed")):
        return False
    subjects = [r"the field( as a whole| overall| itself)?", r"the whole field"]
    if field_name:
        subjects.append(re.escape(field_name) + r"( as a whole| overall| itself)?")
    for subject in subjects:
        for m in re.finditer(rf"(?<!of )\b{subject} ({_FIELD_LOSING_RE})", lowered):
            window = lowered[max(0, m.start() - 40) : m.end()]
            if not any(cue in window for cue in _NEGATION_CUES):
                return False
    return True


_TOTALS_DISAGREE_PHRASES = (
    "discrepancy",
    "difference in total",
    "totals differ",
    "totals disagree",
    "totals don't match",
    "totals do not match",
    "totals don't agree",
    "totals do not agree",
)


def check_reconciliation_claim(narration: str, payload: object) -> bool:
    """For a yield reconciliation payload with totals_discrepancy == false:
    fails a narration that presents the totals as disagreeing. Eval 8's
    whole point is that totals reconcile and only the coverage check finds
    the gap. "No discrepancy in the totals" (negated) still passes.
    """
    if not isinstance(payload, dict) or payload.get("totals_discrepancy") is not False:
        return True
    lowered = narration.lower()
    for phrase in _TOTALS_DISAGREE_PHRASES:
        for m in re.finditer(re.escape(phrase), lowered):
            window = lowered[max(0, m.start() - 40) : m.start()]
            if not any(cue in window for cue in _NEGATION_CUES + ("no ", "without ")):
                return False
    return True


_CAUSE_CUES = (
    "primary reason", "main reason", "primary cause", "main cause", "because of", "due to", "caused by", "the reason",
)
_EFFECT_TERMS = (
    "season effect", "seasonal effect", "season_effect", "field effect", "field_effect",
    "effect of the field", "effect of the season",
)


def check_attribution_not_causal(narration: str, payload: object) -> bool:
    """When a payload carries modeled.attribution: fails a sentence that
    presents season_effect / field_effect (bu/ac yield expectations) as the
    cause of the loss. Eval 2's "the primary reason for the poor results was
    a particularly bad year with a seasonal effect of -5.16" is the
    motivating case -- hail lands in `residual`, not season_effect.
    """
    if not isinstance(payload, dict):
        return True
    modeled = payload.get("modeled") or {}
    if not isinstance(modeled, dict) or not modeled.get("attribution"):
        return True
    for sentence in _sentences(narration):
        if any(c in sentence for c in _CAUSE_CUES) and any(t in sentence for t in _EFFECT_TERMS):
            return False
    return True


# Real-world causes the data never records unless a payload says so. The
# live P3b rerun produced "East 80's profit was significantly lower ... due
# to unusual weather conditions in 2020": the attribution says weather
# explains only -5.16 bu/ac of an -88.4 bu/ac residual, so the cause is
# invented. A sentence fails when it makes a causal claim (a cause cue) about
# one of these nouns and the payload's *facts* never name it.
#
# Each entry is one cause as a word family (a regex), so the verb and plural
# forms a model actually writes are caught too: the grower web app's first
# test let "East 80 lost money in 2020 because the farmer planted too late"
# through, because only the noun "planting" was listed. A family counts as
# supported when any of its forms appears in the payload's facts.
_CAUSE_FAMILIES = (
    r"weather",
    r"rain(?:s|ed|y|fall|falls)?",
    r"droughts?",
    r"dry|dried|dryness",
    r"wet|wetness",
    r"hail(?:s|ed|storms?)?",
    r"frosts?|frosted",
    r"freez(?:e|es|ing)|froze|frozen",
    r"flood(?:s|ed|ing)?",
    r"storms?|stormy",
    r"winds?|windy",
    r"heat|hot",
    r"cold",
    r"temperatures?",
    r"climate",
    r"pests?",
    r"insects?",
    r"diseases?|diseased",
    r"weeds?|weedy",
    r"fung(?:us|i|al)",
    r"soils?",
    r"drainage|drain(?:s|ed)?",
    r"fertility",
    r"nutrients?",
    r"management|managed|mismanag\w*",
    r"planting|planted|replant(?:ed|ing)?|seeding|seeded",
    r"equipment|machinery|breakdowns?",
    r"prices?|priced",
    r"markets?",
)
_CAUSE_FAMILY_RES = tuple(re.compile(rf"\b(?:{f})\b") for f in _CAUSE_FAMILIES)
_CAUSAL_CLAIM_CUES = _CAUSE_CUES + (
    "because", "result of", "resulted from", "driven by", "attributed to",
    "attributable to", "blame", "thanks to", "owing to", "led to", "hurt by",
)
# Label keys added for the model's reading (units / meaning glossaries) name
# example causes ("e.g. hail, pests, management"); they are vocabulary, not
# evidence that the cause happened, so they never support a causal claim.
_GLOSSARY_KEYS = frozenset({"units", "meaning"})


def _factual_text(payload: object) -> str:
    parts: list[str] = []

    def walk(value: object) -> None:
        if isinstance(value, dict):
            for key, item in value.items():
                if key in _GLOSSARY_KEYS:
                    continue
                parts.append(str(key))
                walk(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                walk(item)
        else:
            parts.append(str(value))

    walk(payload)
    return " ".join(parts).lower()


def check_no_unsupported_cause(narration: str, payload: object) -> bool:
    """Fails a sentence that claims a real-world cause (weather, pests,
    soil...) when the payload's facts never name that cause, and, on a
    herbicide answer, one that claims the robot saved money or changed yield. The pipeline
    measures what happened, not why; a cause is supported only when the data
    itself records it.
    """
    if not check_no_herbicide_outcome(narration, payload):
        return False
    facts = _factual_text(payload)
    for sentence in _sentences(narration):
        if not any(cue in sentence for cue in _CAUSAL_CLAIM_CUES):
            continue
        for family in _CAUSE_FAMILY_RES:
            if family.search(sentence) and not family.search(facts):
                return False
    return True

# A number written with a unit in the narration ("172.6 mm", "41.22 gal/ac",
# "6.93 inches") must match a payload value recorded in that same unit. This
# is what catches a sentence that reads a gal/ac log entry as lb N/ac, or a
# soil figure in inches as rain in mm -- each number is grounded on its own,
# so plain grounding can't see the swap.
_UNIT_NUMBER_RE = re.compile(
    r"(?<![\d.])(\d[\d,]*\.?\d*)\s*"
    r"(mm\b|millimet(?:er|re)s?\b|inch(?:es)?\b|in(?=[).,;]|$)|gal(?:lons?)?\b|lbs?\b|pounds?\b"
    r"|qts?\b|quarts?\b|(?-i:L)\b|lit(?:er|re)s?\b|acres?\b|ac\b|hectares?\b|ha\b)",
    re.IGNORECASE,
)


def _unit_family(token: str) -> str:
    t = token.lower()
    if t.startswith(("mm", "millimet")):
        return "mm"
    if t.startswith("in"):
        return "in"
    if t.startswith("gal"):
        return "gal"
    if t.startswith(("qt", "quart")):
        return "qt"
    if t == "l" or t.startswith("lit"):
        return "L"
    if t.startswith("ac"):
        return "ac"
    if t.startswith(("ha", "hectare")):
        return "ha"
    return "lb"


# Volume and area units on a herbicide payload: "qt" / "qt/ac", "L" (the
# robot's own log), "ac" / "ha" (field and sprayed area).
def _volume_or_area_family(unit: str) -> str | None:
    u = unit.split("/")[0].split(" ")[0]
    return {"qt": "qt", "L": "L", "ac": "ac", "ha": "ha"}.get(u)


def _payload_unit_values(payload: object) -> dict[str, set[float]]:
    found: dict[str, set[float]] = {}
    # Acre figures are only unit-checked on a herbicide answer, where the
    # robot's sprayed acres and the field's acres sit side by side.
    herbicide = isinstance(payload, dict) and "herbicide_by_season" in payload

    def add(family: str, value: object) -> None:
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            found.setdefault(family, set()).add(float(value))

    def walk(value: object) -> None:
        if isinstance(value, dict):
            unit = str(value.get("unit") or "")
            logged_unit = str(value.get("as_logged_unit") or "")
            for key, item in value.items():
                if not isinstance(key, str):
                    continue
                if key.endswith("_mm"):
                    add("mm", item)
                elif key.endswith("_in"):
                    add("in", item)
                elif "lb_n" in key or key.endswith("_lb_ac"):
                    add("lb", item)
                elif key == "rate" and unit.startswith("lb"):
                    add("lb", item)
                elif key == "as_logged_rate" and logged_unit.startswith("gal"):
                    add("gal", item)
                elif key == "as_logged_rate" and logged_unit.startswith("lb"):
                    add("lb", item)
                elif key.endswith("_qt_ac"):
                    add("qt", item)
                elif key == "rate" and unit.startswith("qt"):
                    add("qt", item)
                elif key == "as_logged_rate" and _volume_or_area_family(logged_unit):
                    add(_volume_or_area_family(logged_unit), item)
                elif herbicide and key in ("acres", "acres_sprayed"):
                    add("ac", item)
                elif key == "as_logged_herbicide":
                    fam = _volume_or_area_family(str(value.get("as_logged_herbicide_unit") or ""))
                    if fam:
                        add(fam, item)
                elif key == "as_logged_area_sprayed":
                    fam = _volume_or_area_family(str(value.get("as_logged_area_unit") or ""))
                    if fam:
                        add(fam, item)
                walk(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                walk(item)

    walk(_without_provenance(payload))
    return found


def check_units_consistent(narration: str, payload: object) -> bool:
    """Fails a sentence that puts a unit on a number the payload records in
    a different unit (or not at all). Applies only to payloads that carry
    unit-tagged values (weather, soil, as-applied); others pass untouched.
    """
    by_unit = _payload_unit_values(payload)
    if not by_unit:
        return True
    for number, unit in _UNIT_NUMBER_RE.findall(narration):
        value = _parse_number(number)
        if value is None:
            continue
        allowed = by_unit.get(_unit_family(unit), set())
        if not any(_close(value, v) for v in allowed):
            return False
    return True


# A count of years or seasons the model writes as a word slips past
# grounding, which only reads digits. Seen live: "a breakdown ... over the
# past five years" on a nitrogen history with four logged seasons, and
# "below-average rainfall compared to the previous ten seasons" on 2018's
# weather, whose 10-season average includes 2018 itself.
_COUNT_WORDS = {
    w: i
    for i, w in enumerate(
        "two three four five six seven eight nine ten eleven twelve thirteen fourteen "
        "fifteen sixteen seventeen eighteen nineteen twenty".split(),
        start=2,
    )
}
_SEASON_COUNT_RE = re.compile(
    r"\b(?:(previous|prior|preceding|past|last)\s+)?"
    rf"(\d{{1,2}}|{'|'.join(_COUNT_WORDS)})\s+"
    r"(?:(?:consecutive|recorded|logged|growing|crop|full|previous|prior|past)\s+)*"
    r"(?:years?|seasons?|harvests?)\b",
    re.IGNORECASE,
)


def _is_year(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 1900 <= value <= 2100


def _payload_season_counts(payload: object) -> set[int]:
    """Every season count the payload supports: num_*season* fields, the
    length of each list of seasons, and how many distinct seasons it covers."""
    counts: set[int] = set()
    years: set[int] = set()

    def walk(value: object) -> None:
        if isinstance(value, dict):
            for key, item in value.items():
                key_s = str(key)
                if key_s.isdigit() and _is_year(int(key_s)):
                    years.add(int(key_s))
                if "season" in key_s:
                    if key_s.startswith("num_") and isinstance(item, int):
                        counts.add(item)
                    elif _is_year(item):
                        years.add(item)
                    elif isinstance(item, (list, tuple)) and item and all(map(_is_year, item)):
                        years.update(item)
                        counts.add(len(set(item)))
                walk(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                walk(item)

    walk(_without_provenance(payload))
    if years:
        counts.add(len(years))
    return counts


def check_season_count(narration: str, payload: object) -> bool:
    """Fails a sentence that counts years or seasons ("over the past five
    years", "10 recorded seasons") when that count isn't one the payload
    holds, or that compares one season with the "previous"/"prior" N --
    every comparison these tools make includes the season itself.
    """
    matches = _SEASON_COUNT_RE.findall(narration)
    if not matches:
        return True
    allowed = _payload_season_counts(payload)
    one_season = isinstance(payload, dict) and _is_year(payload.get("season"))
    for qualifier, count in matches:
        n = int(count) if count.isdigit() else _COUNT_WORDS[count.lower()]
        if n < 2:
            continue  # "1 season" / "one season" is phrasing, not a window
        if n not in allowed:
            return False
        if one_season and qualifier.lower() in ("previous", "prior", "preceding"):
            return False
    return True


# A herbicide answer is about quarts of product, nothing else: the records
# hold no robot cost, savings or yield, so a sentence that claims one (the
# robot "saved money", "paid for itself", "raised yield") claims an effect
# the records don't show. Part of the unsupported-cause check (see
# check_no_unsupported_cause), so the grower still sees one list of checks.
_OUTCOME_RE = re.compile(
    r"\$|\b(?:dollars?|money|costs?|costly|cheaper|expensive|savings|profit\w*|revenue"
    r"|paid|pays?|payback|yields?|bushels?|bu/ac)\b",
    re.IGNORECASE,
)


def check_no_herbicide_outcome(narration: str, payload: object) -> bool:
    """Fails a sentence on a herbicide answer that claims money or yield."""
    if not (isinstance(payload, dict) and "herbicide_by_season" in payload):
        return True
    return not _OUTCOME_RE.search(narration)


SEMANTIC_CHECKS = {
    "sign": check_sign_consistency,
    "zone_premise": check_zone_premise,
    "reconciliation": check_reconciliation_claim,
    "attribution": check_attribution_not_causal,
    "unsupported_cause": check_no_unsupported_cause,
    "units": check_units_consistent,
    "season_count": check_season_count,
}


def failed_semantic_checks(narration: str, payload: object) -> list[str]:
    """Names of every semantic check the narration fails, in a fixed order."""
    return [name for name, check in SEMANTIC_CHECKS.items() if not check(narration, payload)]
