"""Turns a farm-host AnswerResult into the HTML panels the grower web app
shows. Pure functions with no Gradio import, so they can be tested without a
browser, a model, or the MCP servers.

Every string that comes from the records or the model is passed through
html.escape: field names, notes and the model's sentence are untrusted text
and must never become markup.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from dataclasses import replace as dataclass_replace
from html import escape
from pathlib import Path

from farm_host.cli import REPO_ROOT as _REPO_ROOT
from farm_host.cli import AnswerResult
from farm_host.examples import EXAMPLES_LABEL
from farm_host.farms import Farm
from farm_host.followups import TOPIC_LABELS, next_context, resolved_label
from farm_model.narrator import NarrationOutcome
from farm_model.query_schema import QueryIntent
from farm_model.query_schema import FollowUpContext

from .compare import COMPARE_LINK_HTML
from .story import story_link_html
from .checking import REPLAY_HTML, check_dots_html, record_chips_html, stamp_html, traced_html
from .icons import EXAMPLE_ICONS, icon_svg
from .farmmap import answer_heading_html, yield_box_html
from .pictures import headline, picture_html
from .proof import SEE_WHAT_IT_WROTE, door_html, proof_html

# The checks a model-written sentence must pass before a grower sees it, in
# the order the narrator runs them. Labels are plain language on purpose:
# this panel is the AI-literacy lesson.
CHECKS: tuple[tuple[str, str], ...] = (
    ("ungrounded", "Every number in it appears in your records"),
    ("verdict", "It agrees with the verified answer"),
    ("sign", "Gains are gains and losses are losses"),
    ("zone_premise", "It describes the right zones"),
    ("reconciliation", "It says correctly whether two records agree"),
    ("attribution", "It doesn't treat a modeled estimate as a proven cause"),
    ("unsupported_cause", "It doesn't name a cause your records don't show"),
    ("units", "Every number keeps its own unit (mm, inches, lb, gallons, quarts)"),
    ("season_count", "Any count of years or seasons matches your records"),
)
_CHECK_LABELS = dict(CHECKS)

# Keys that are bookkeeping for the software, not figures a grower needs.
_HIDDEN_KEYS = {"canonical_id", "provenance", "modeled", "unavailable_reason"}

_LABELS = {
    "verdict": "Verdict",
    "field_name": "Field",
    "display_name": "Field",
    "season": "Season",
    "seasons": "Seasons",
    "outlier_seasons": "Outlier seasons",
    "median_profit_per_acre": "Median profit per acre",
    "num_seasons": "Seasons on record",
    "num_loss_seasons": "Seasons with a loss",
    "loss_rate": "Share of seasons with a loss",
    "total_profit": "Total profit",
    "total_revenue": "Total revenue",
    "total_cost": "Total cost",
    "field_acres": "Field acres",
    "field_profit": "Field profit",
    "zone_index": "Zone",
    "acres": "Acres",
    "available": "Data available",
    "point_count": "Yield points",
    "yield_bu_ac": "Yield (bu/ac)",
    "revenue": "Revenue",
    "cost": "Cost",
    "profit": "Profit",
    "scale_total_bu": "Scale tickets (bu)",
    "monitor_total_bu": "Yield monitor (bu)",
    "pct_diff": "Difference",
    "totals_discrepancy": "Totals disagree",
    "coverage_gap_bins": "Coverage gap bins",
    "coverage_gap_flagged": "Coverage gap found",
    "line_item": "Line item",
    "ledger_cost_per_ac": "Ledger ($/ac)",
    "as_applied_derived_cost_per_ac": "From as-applied ($/ac)",
    "outlier_flagged": "Flagged",
    "canonical_boundary_name": "Field it refers to",
    "method": "How it was matched",
    "note": "Note",
    "season_effect": "Weather effect",
    "field_effect": "Field effect",
    "residual": "Unexplained",
    "asked_name": "Name you asked about",
    "total_precip_mm": "Rain (mm)",
    "farm_average_precip_mm": "Farm average rain (mm)",
    "pct_vs_farm_average": "Versus farm average",
    "num_seasons_compared": "Seasons compared",
    "precip_rank_driest": "Rank, driest first",
    "crop_water_need_mm": "Crop water need (mm)",
    "precip_short_of_need_mm": "Short of need (mm)",
    "heat_stress_days": "Days above heat threshold",
    "farm_average_heat_stress_days": "Farm average hot days",
    "heat_stress_threshold_c": "Heat threshold (°C)",
    "awc_in": "Soil water capacity (in)",
    "farm_min_awc_in": "Farm lowest (in)",
    "min_field_name": "Lowest field",
    "farm_max_awc_in": "Farm highest (in)",
    "max_field_name": "Highest field",
    "num_current_fields": "Current fields",
    "crop": "Crop",
    "logged": "As-applied log exists",
    "logged_seasons": "Seasons with logs",
    "applied_inputs": "Applied inputs",
    "input": "Input",
    "product": "Product",
    "rate": "Rate",
    "unit": "Unit",
    "as_logged_rate": "As logged",
    "as_logged_unit": "Logged unit",
    "converted": "Converted",
    "nitrogen_lb_n_ac": "Nitrogen (lb N/ac)",
    "uan32_lb_n_per_gal": "UAN 32% (lb N per gallon)",
    "nitrogen_by_season": "Nitrogen by season",
    "nitrogen_by_crop": "Nitrogen range by crop",
    "n_lb_n_ac": "Nitrogen (lb N/ac)",
    "min_lb_n_ac": "Lowest (lb N/ac)",
    "min_season": "Lowest in",
    "max_lb_n_ac": "Highest (lb N/ac)",
    "max_season": "Highest in",
    "spread_lb_n_ac": "Spread (lb N/ac)",
    "logs_start_season": "Logs start",
    "herbicide_by_season": "Herbicide by season",
    "herbicide_qt_ac": "Herbicide (qt/ac, whole field)",
    "robot": "Weeding robot",
    "robot_seasons": "Robot seasons",
    "passes": "Robot passes",
    "sprayed_rate_qt_ac": "On sprayed spots (qt/ac)",
    "acres_sprayed": "Acres sprayed",
    "pct_acres_sprayed": "Share of acres sprayed",
    "weeds_removed_blade": "Weeds pulled by blade",
    "weeds_spot_sprayed": "Weeds spot-sprayed",
    "as_logged_herbicide": "Robot logged (herbicide)",
    "as_logged_herbicide_unit": "Robot's herbicide unit",
    "as_logged_area_sprayed": "Robot logged (area sprayed)",
    "as_logged_area_unit": "Robot's area unit",
    "robot_season": "Robot season",
    "robot_qt_ac": "Robot (qt/ac)",
    "sprayer_seasons": "Sprayer seasons compared",
    "num_sprayer_seasons": "Sprayer seasons",
    "sprayer_avg_qt_ac": "Sprayer average (qt/ac)",
    "difference_qt_ac": "Difference (qt/ac)",
    "pct_difference": "Difference",
    "robot_used": "Robot used",
}

_VERDICTS = {
    "bad_field": "Bad field (a repeating pattern)",
    "bad_year": "Bad year (a one-season outlier)",
    "consistently_profitable": "Consistently profitable",
    "no_data": "Not enough data",
}

_REPEATED_CONTEXT_KEYS = {"field_name", "season", "available", "calibrated"}

_MONEY_HINTS = ("profit", "revenue", "cost")
_PERCENT_KEYS = {"pct_diff", "loss_rate"}
# Whole-number percentages computed by the tool itself (not 0-1 fractions).
_WHOLE_PERCENT_KEYS = {"pct_vs_farm_average"}
# Whole-number shares with no sign (a difference's direction is said in words).
_PLAIN_PERCENT_KEYS = {"pct_acres_sprayed", "pct_difference"}
_YEAR_KEYS = {
    "season", "zone_index", "min_season", "max_season", "logs_start_season", "robot_season",
}


def _label(key: str) -> str:
    return _LABELS.get(key, key.replace("_", " ").capitalize())


def format_value(key: str, value: object) -> str:
    """One cell's display text, already HTML-escaped."""
    if value is None:
        return "&mdash;"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if key == "verdict" and isinstance(value, str):
        return escape(_VERDICTS.get(value, value))
    if isinstance(value, (int, float)):
        if key in _WHOLE_PERCENT_KEYS:
            return f"{value:+d}%"
        if key in _PLAIN_PERCENT_KEYS:
            return f"{value}%"
        if key in _PERCENT_KEYS:
            return f"{value * 100:+.1f}%" if key == "pct_diff" else f"{value * 100:.0f}%"
        if key.endswith("_per_ac") or key.endswith("_per_acre") or (
            any(h in key for h in _MONEY_HINTS) and isinstance(value, float)
        ):
            sign = "-" if value < 0 else ""
            return f"{sign}${abs(value):,.2f}"
        if isinstance(value, float):
            return f"{value:,.2f}" if not key.endswith("_per_gal") else f"{value:g}"
        if key in _YEAR_KEYS:
            return str(value)
        return f"{value:,}"
    if isinstance(value, list) and all(not isinstance(v, (dict, list)) for v in value):
        return escape(", ".join(str(v) for v in value)) or "&mdash;"
    return escape(str(value))


def _cell_class(key: str, value: object) -> str:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        cls = "num"
        if value < 0 and (any(h in key for h in _MONEY_HINTS) or key in ("residual",)):
            cls += " neg"
        return cls
    if isinstance(value, bool) and value and key in (
        "totals_discrepancy",
        "coverage_gap_flagged",
        "outlier_flagged",
    ):
        return "flag"
    return ""


def _is_scalarish(v: object) -> bool:
    if isinstance(v, list):
        return all(not isinstance(x, (dict, list)) for x in v)
    return not isinstance(v, dict)


def _scalar_rows(payload: dict) -> list[tuple[str, object]]:
    rows: list[tuple[str, object]] = []
    for key, value in payload.items():
        if key in _HIDDEN_KEYS or key == "note":
            continue
        if isinstance(value, dict) and value and all(isinstance(v, dict) for v in value.values()):
            continue  # a group of records (e.g. nitrogen by crop): its own table
        if isinstance(value, dict):
            rows.extend(
                (k, v) for k, v in value.items() if k not in _HIDDEN_KEYS and _is_scalarish(v)
            )
        elif isinstance(value, list) and value and isinstance(value[0], dict):
            continue  # shown as its own table
        else:
            rows.append((key, value))
    return rows


_FLAG_KEYS = ("totals_discrepancy", "coverage_gap_flagged", "outlier_flagged")


def _is_flagged(record: dict) -> bool:
    return any(record.get(k) is True for k in _FLAG_KEYS)


def _table(records: list[dict], caption: str | None = None) -> str:
    keys: list[str] = []
    for rec in records:
        for k, v in rec.items():
            if k in _HIDDEN_KEYS or k in keys or isinstance(v, dict) or k == "meaning":
                continue
            keys.append(k)
    # Drop columns that are empty in every row, long notes (shown below the
    # table instead), and context columns that repeat one value in every row.
    keys = [
        k
        for k in keys
        if k != "note"
        and any(rec.get(k) not in (None, "", []) for rec in records)
        and not (
            k in _REPEATED_CONTEXT_KEYS
            and len(records) > 1
            and len({str(rec.get(k)) for rec in records}) == 1
        )
    ]
    head = "".join(f"<th>{escape(_label(k))}</th>" for k in keys)
    body = "".join(
        "<tr>"
        + "".join(
            f'<td class="{_cell_class(k, rec.get(k))}">{format_value(k, rec.get(k))}</td>'
            for k in keys
        )
        + "</tr>"
        for rec in records
    )
    cap = f"<caption>{escape(caption)}</caption>" if caption else ""
    notes = "".join(
        f'<p class="pf-note{"" if _is_flagged(rec) else " pf-note-ok"}">'
        f'{escape(str(rec["note"]))}</p>'
        for rec in records
        if rec.get("note")
    )
    return (
        f'<div class="pf-table-wrap"><table class="pf-table">{cap}<thead><tr>{head}</tr>'
        f"</thead><tbody>{body}</tbody></table></div>{notes}"
    )


@dataclass(frozen=True)
class AnswerView:
    answer_html: str
    checks_html: str
    figures_html: str
    source_html: str
    # The one-line summaries shown on the folded "How we checked it" and
    # "The numbers behind it" panels, and whether the checks open by
    # themselves (they do when the AI's sentence was withheld).
    checks_summary: str = ""
    checks_tone: str = "ok"
    checks_open: bool = False
    figures_summary: str = ""
    figures_tone: str = "ok"


_EMPTY_CHECKS = (
    '<p class="pf-muted">After you ask, this shows every check the AI\'s sentence had to pass '
    "before you were allowed to see it.</p>"
)
_EMPTY_FIGURES = (
    '<p class="pf-muted">The exact figures from your records that the answer is built on.</p>'
)
_EMPTY_SOURCE = '<p class="pf-muted">Which records were read, and which tool read them.</p>'


def empty_view() -> AnswerView:
    return AnswerView(
        answer_html=(
            '<div class="pf-answer pf-answer-empty">'
            "<p>Click a field on the map, or type a question above. "
            "Answers come only from your own records.</p></div>"
        ),
        checks_html=_EMPTY_CHECKS,
        figures_html=_EMPTY_FIGURES,
        source_html=_EMPTY_SOURCE,
    )


NEW_SUBJECT_LABEL = "\u21ba New subject"
NEW_SUBJECT_HTML = (
    '<button type="button" class="pf-newsub" title="Forget this field and year, '
    f'and start a new subject">{NEW_SUBJECT_LABEL}</button>'
)


def subject_html(label: str, button: bool = True) -> str:
    """The "Talking about:" line, with the "New subject" button that forgets
    it (left out where the button is already beside the map). The button is plain HTML; the page
    script (app.NEW_SUBJECT_JS) passes its click on to the app's hidden
    Clear button, so there is one way to start over, not two."""
    return (
        '<div class="pf-resolved"><p><span>Talking about:</span> '
        f"{escape(label)}</p>{NEW_SUBJECT_HTML if button else ''}</div>"
    )


def _resolved_html(result: AnswerResult) -> str:
    """Which question was actually answered -- most useful for a follow-up
    like "what about East 80?", where a wrong guess would otherwise look
    exactly like a right answer."""
    label = resolved_label(result)
    return subject_html(label) if label else ""


def context_label(context: FollowUpContext) -> str | None:
    """What a follow-up would build on, as a "Talking about:" label."""
    parts = [p for p in (context.field_name, context.season) if p is not None]
    if context.intent is not None:
        parts.append(TOPIC_LABELS.get(context.intent, context.intent.value.replace("_", " ")))
    return " \u00b7 ".join(str(p) for p in parts) or None


def with_subject(view: AnswerView, context: FollowUpContext | None) -> AnswerView:
    """An answer card with no "Talking about:" line of its own (a refusal,
    say) still shows what the next question builds on, if anything, so
    "New subject" is there whenever there is a subject to forget."""
    if context is None or "pf-resolved" in view.answer_html:
        return view
    label = context_label(context)
    html = view.answer_html
    if not label or not html.startswith("<div"):
        return view
    end = html.index(">") + 1
    return dataclass_replace(view, answer_html=html[:end] + subject_html(label) + html[end:])


# Refusals where the grower's question didn't match a lookup: point them to
# the example list rather than leave them guessing what to type.
_POINT_TO_EXAMPLES = {"invalid_output", "out_of_scope"}


def _capabilities_html(result: AnswerResult, resolved: str) -> str:
    """ "What can I ask?": the question types, one example each. Written by
    code from the same list as the example buttons; no AI, nothing checked."""
    items = "".join(
        f'<li><span class="pf-cap-type">{icon_svg(EXAMPLE_ICONS[heading])}{escape(heading)}</span>'
        f'<span class="pf-cap-example">e.g. \u201c{escape(example)}\u201d</span></li>'
        for heading, example in result.capabilities or ()
    )
    return (
        '<div class="pf-answer pf-answer-capabilities">'
        f"{resolved}"
        '<p class="pf-eyebrow">Questions I can answer</p>'
        f"<p>I answer {len(result.capabilities or ())} kinds of questions about your own "
        "records. One example of each:</p>"
        f'<ul class="pf-capabilities">{items}</ul>'
        f'<p class="pf-muted">More examples are under \u201c{escape(EXAMPLES_LABEL)}\u201d, under '
        "the question box. I only look back at your records: I don't predict, recommend, "
        "or explain terms.</p></div>"
    )


def _answer_html(result: AnswerResult) -> str:
    n = result.narration
    resolved = _resolved_html(result)
    if result.capabilities:
        return _capabilities_html(result, resolved)
    if not result.ok:
        title = {
            "model_unreachable": "The local AI model isn't running",
            "invalid_output": "I couldn't match that to a question I can answer",
            "out_of_range": "That's outside the seasons in your records",
            "out_of_scope": "I couldn't match that to a question I can answer",
            "unresolved_followup": "I wasn't sure which field or season you meant",
            "season_not_named": "I wasn't sure which season you meant",
            "tool_refused": "Your records don't have an answer to that",
            "server_timeout": "The lookup took too long to start",
            "error": "Something went wrong on this computer",
        }.get(result.refusal_kind or "", "No answer this time")
        examples_hint = (
            '<p class="pf-examples-hint">Not sure what to ask? Open '
            f"<strong>{escape(EXAMPLES_LABEL)}</strong> under the question box.</p>"
            if result.refusal_kind in _POINT_TO_EXAMPLES
            else ""
        )
        return (
            '<div class="pf-answer pf-answer-refused">'
            f"{resolved}"
            f'<p class="pf-eyebrow">{escape(title)}</p>'
            f"<p>{escape(result.text)}</p>"
            f"{examples_hint}"
            '<p class="pf-muted">Saying "I don\'t know" is part of the design: '
            "this tool would rather refuse than guess.</p></div>"
        )
    if n is None:  # a caller that didn't come through the narrated path
        return f'<div class="pf-answer">{resolved}<p>{escape(result.text)}</p></div>'

    # The quiet card: a headline, the calculated sentence, one picture, and
    # the proof behind one button. Each number in the sentence points to
    # where it came from; static/checking.js plays that, and the AI
    # sentence's checks, when "Watch it being checked" is clicked.
    fm = result.field_map
    label = resolved_label(result)
    intent = result.query.intent if result.query else None
    head = headline(intent, result.payload, result.query.raw_name if result.query else None)
    parts = ['<div class="pf-answer pf-quiet pf-checking">', _corner_html(fm, result.payload)]
    parts.append('<div class="pf-say">')
    if head:
        parts.append(f'<h2 class="pf-headline">{escape(head)}</h2>')
    first, rest = split_lead(n.lead)
    more = (
        f' <span class="pf-lead-rest">{traced_html(rest, fm)}</span>'
        '<button type="button" class="pf-lead-more" aria-expanded="false">Read the rest</button>'
        if rest
        else ""
    )
    parts.append(
        f'<p class="pf-lead pf-line-verified">{traced_html(first, fm)}{more}</p></div>'
    )
    withheld = bool(n.rejected_texts) and not n.context
    if withheld:
        parts.append(_withheld_html(n))
    picture = picture_html(intent, result.payload, fm, next_context(result, None), short=withheld)
    if not picture and intent is not QueryIntent.RESOLVE_FIELD_NAME:
        picture = f'<div class="pf-picture pf-pic-figures">{_figures_html(result, modeled=False)}</div>'
    parts.append(picture)  # what a name refers to is on the small map: no picture of its own
    parts.append(
        proof_html(
            subject=subject_html(label, button=False) if label else "",
            records=_proof_records_html(result),
            numbers=_proof_numbers_html(result),
            ai=_proof_ai_html(n, fm),
            watch=REPLAY_HTML,
            compare=COMPARE_LINK_HTML,
            heading=answer_heading_html(fm),
            yield_box=yield_box_html(fm or {}),
            story_link=story_link_html(fm),
        )
    )
    parts.append(door_html(stamp_html("Every number comes from your records", "ver")))
    # The terminal's "Therefore:" line (result.therefore) is left off the
    # card: it restates the calculated answer, and the card's job is to show
    # growers which sentence is arithmetic and which is the AI's.
    parts.append("</div>")
    return "".join(parts)


# A calculated answer longer than this shows its first sentences, and the
# rest on a click: several question types spell out every season.
_LEAD_ROOM = 240


def split_lead(text: str) -> tuple[str, str]:
    """(what shows, what waits behind "Read the rest"), cut only between
    sentences, and only when the whole is too long to read at a glance."""
    if len(text) <= _LEAD_ROOM:
        return text, ""
    sentences = re.split(r"(?<=[.!?]) (?=[A-Z\u201c])", text)
    shown = sentences[0]
    i = 1
    while i < len(sentences) and len(shown) + 1 + len(sentences[i]) <= _LEAD_ROOM:
        shown += " " + sentences[i]
        i += 1
    return shown, " ".join(sentences[i:])


def _corner_html(field_map: dict | None, payload: dict | None = None) -> str:
    """The words under the small map: which field this is, or the whole
    farm, and the way back to the big map."""
    selected = (field_map or {}).get("selected")
    fields = (field_map or {}).get("fields") or []
    if selected:
        acres = selected.get("acres")
        size = f" \u00b7 {acres:,.0f} acres" if acres else ""
        words = f'Field: <strong>{escape(selected["name"])}</strong>{size}'
    elif fields and (payload or {}).get("num_fields") in (None, len(fields)):
        words = f"<strong>Whole farm</strong> \u00b7 {len(fields)} fields"
    else:
        # An answer over several seasons can count fields since merged or
        # split, which the map no longer has: two counts side by side would
        # look like a mistake.
        words = "<strong>Whole farm</strong>"
    return f'<div class="pf-corner"><p>{words}</p>{NEW_SUBJECT_HTML}</div>'


def _failed_names(n: NarrationOutcome) -> tuple[str, ...]:
    return tuple(n.failed_checks[-1]) if n.failed_checks else ()


# What the AI's blocked sentence did, for the warning on the answer itself.
_WHY_STOPPED = {
    "ungrounded": "It used a number your records don't have",
    "verdict": "It disagreed with the answer calculated from your records",
    "sign": "It mixed up a gain and a loss",
    "zone_premise": "It described the wrong part of the field",
    "reconciliation": "It got wrong whether two records agree",
    "attribution": "It treated a modeled estimate as a proven cause",
    "unsupported_cause": "It named a cause your records don't show",
    "units": "It mixed up a number's unit",
    "season_count": "It miscounted the seasons",
}


def _withheld_html(n: NarrationOutcome) -> str:
    """The AI's sentence failed a check: said on the answer itself, never
    only behind the proof. The blocked words aren't here; "See what it
    wrote" opens "How we checked it", which has them struck out."""
    why = next((_WHY_STOPPED[name] for name, _ in CHECKS if name in _failed_names(n)),
               "It failed a check")
    return (
        '<div class="pf-line-withheld"><p><strong>We stopped the AI\u2019s own sentence.</strong> '
        f"{escape(why)}, so it isn\u2019t part of this answer. {SEE_WHAT_IT_WROTE}</p></div>"
    )


def _proof_records_html(result: AnswerResult) -> str:
    n = len(result.records or ())
    chips = record_chips_html(result.records)
    if not n:
        return "<p>The farm\u2019s own files, listed under the numbers.</p>"
    return f"{chips}<p>{n:,} file{'s' if n != 1 else ''} and tabs.</p>"


# Said already, by the headline and the small map.
_PROOF_SKIP = {"verdict", "field_name", "asked_name", "display_name", "season", "crop", "logged"}


def _proof_numbers_html(result: AnswerResult) -> str:
    """The first few figures; the panel it links to has them all."""
    rows = [(k, v) for k, v in _scalar_rows(result.payload or {}) if k not in _PROOF_SKIP][:4]
    if not rows:
        return f"<p>{escape(_figures_summary(result)[0])}, straight from your records.</p>"
    return "<dl>" + "".join(
        f"<div><dt>{escape(_label(k))}</dt><dd>{format_value(k, v)}</dd></div>" for k, v in rows
    ) + "</dl>"


def _proof_ai_html(n: NarrationOutcome, fm: dict | None) -> str:
    """What the AI added, and how its checks went."""
    if n.context:
        return (
            '<div class="pf-line pf-line-model">'
            f'<span class="pf-tag pf-tag-model">{icon_svg("ai-checked")}Added by the AI, then checked</span>'
            f"<p>{traced_html(n.context, fm)}</p>"
            f'<p class="pf-dots-row">{check_dots_html(CHECKS)}'
            f'{stamp_html(f"Passed all {len(CHECKS)} checks")}</p></div>'
        )
    if n.rejected_texts:
        failed_names = _failed_names(n)
        failed = len(set(failed_names)) or 1
        first_fail = next((label for name, label in CHECKS if name in failed_names), None)
        why = f"Failed: {first_fail}" if first_fail else "It failed a check"
        # pf-anim-ai shows only while the checking plays: the script copies
        # the sentence in from "How we checked it", so the answer card
        # itself never holds the blocked text.
        return (
            f'<p class="pf-ai-stopped"><strong>Nothing: we stopped it.</strong> Its sentence failed '
            f"{failed} of {len(CHECKS)} checks. {SEE_WHAT_IT_WROTE}</p>"
            '<div class="pf-line pf-line-model pf-anim-ai" aria-hidden="true">'
            f'<span class="pf-tag pf-tag-model">{icon_svg("ai-checked")}Written by the AI, now being checked</span>'
            '<p class="pf-anim-text"></p>'
            f'<p class="pf-dots-row">{check_dots_html(CHECKS, failed_names)}'
            f'<span class="pf-why">&#10007; {escape(why)}</span></p></div>'
        )
    return (
        "<p><strong>Nothing this time.</strong> The AI had nothing to add, so all you see is the "
        "answer calculated from your records.</p>"
    )


def _check_list(failed: tuple[str, ...] | list[str]) -> str:
    """Every check in order, marked passed or failed; any failed check the
    labels don't know yet is listed too, never dropped."""
    failed = tuple(failed)
    items = [
        f'<li class="{"fail" if name in failed else "pass"}">'
        f'<span class="pf-mark" aria-hidden="true">{"&#10007;" if name in failed else "&#10003;"}'
        f"</span>{escape(label)}</li>"
        for name, label in CHECKS
    ]
    items += [
        f'<li class="fail"><span class="pf-mark" aria-hidden="true">&#10007;</span>'
        f"{escape(name)}</li>"
        for name in failed
        if name not in _CHECK_LABELS
    ]
    return '<ul class="pf-checks">' + "".join(items) + "</ul>"


def _failed_and_passed(failed: tuple[str, ...] | list[str]) -> str:
    """The failed checks in full, then the passed ones folded to one line."""
    failed = tuple(failed)
    bad = [
        f'<li class="fail"><span class="pf-mark" aria-hidden="true">&#10007;</span>'
        f"{escape(_CHECK_LABELS.get(name, name))}</li>"
        for name in dict.fromkeys(failed)
    ]
    good = [
        f'<li class="pass"><span class="pf-mark" aria-hidden="true">&#10003;</span>'
        f"{escape(label)}</li>"
        for name, label in CHECKS
        if name not in failed
    ]
    out = '<ul class="pf-checks">' + "".join(bad) + "</ul>"
    if good:
        out += (
            f'<details class="pf-passed"><summary>{len(good)} other check'
            f'{"s" if len(good) != 1 else ""} passed</summary>'
            '<ul class="pf-checks">' + "".join(good) + "</ul></details>"
        )
    return out


def _checks_html(result: AnswerResult) -> str:
    n = result.narration
    if not result.ok or n is None:
        return (
            '<p class="pf-muted">No AI sentence was written, so there was nothing to check. '
            "The question was stopped before any numbers were looked up or described.</p>"
            if result.refusal_kind != "tool_refused"
            else '<p class="pf-muted">The lookup ran, but your records had no answer, '
            "so nothing was written for the AI to check.</p>"
        )

    out: list[str] = []
    if n.context:
        out.append(
            '<p class="pf-verdict pf-ok">The AI\'s sentence passed all '
            f"{len(CHECKS)} checks"
            + (f" on try {len(n.rejected_texts) + 1}" if n.rejected_texts else "")
            + ", so it's shown.</p>"
        )
        out.append(_check_list(()))
    elif n.rejected_texts:
        # What it wrote, struck out, and only the check(s) that stopped it;
        # the ones it passed fold away under one line.
        tries = len(n.rejected_texts)
        for i, (failed, text) in enumerate(zip(n.failed_checks, n.rejected_texts), start=1):
            if tries > 1:
                out.append(f'<p class="pf-try">Try {i} of {tries}</p>')
            out.append(f'<blockquote class="pf-struck">{escape(text)}</blockquote>')
            out.append(_failed_and_passed(failed))
        return "".join(out)
    else:
        out.append(
            '<p class="pf-verdict pf-ok">The AI had nothing to add, so you see only the '
            "answer calculated from your records.</p>"
        )

    # When a later try passed, the rejected ones stay folded away.
    for i, (failed, text) in enumerate(zip(n.failed_checks, n.rejected_texts), start=1):
        out.append(
            '<details class="pf-rejected">'
            f"<summary>Try {i}: what the AI wrote, and why it was blocked</summary>"
            f"<blockquote>{escape(text)}</blockquote>{_check_list(failed)}"
            "</details>"
        )
    return "".join(out)


def _figures_html(result: AnswerResult, modeled: bool = True) -> str:
    payload = result.payload
    if not payload:
        return '<p class="pf-muted">No figures were looked up for this question.</p>'
    if "error" in payload:
        return f'<p class="pf-muted">{escape(str(payload.get("error")))}</p>'

    out: list[str] = []
    rows = _scalar_rows(payload)
    if rows:
        out.append('<dl class="pf-figures">')
        out += [
            f"<div><dt>{escape(_label(k))}</dt>"
            f'<dd class="{_cell_class(k, v)}">{format_value(k, v)}</dd></div>'
            for k, v in rows
        ]
        out.append("</dl>")
    if payload.get("note"):
        cls = "pf-note" if _is_flagged(payload) else "pf-note pf-note-ok"
        out.append(f'<p class="{cls}">{escape(str(payload["note"]))}</p>')
    for key, value in payload.items():
        if key in _HIDDEN_KEYS:
            continue
        if isinstance(value, list) and value and isinstance(value[0], dict):
            out.append(_table(value, caption=_label(key) if key != "results" else None))
        elif (
            isinstance(value, dict)
            and value
            and key not in ("modeled",)
            and all(isinstance(v, dict) for v in value.values())
        ):
            # {"corn": {...}, "soybean": {...}} -> one row per group.
            out.append(_table([{"crop": k, **v} for k, v in value.items()], caption=_label(key)))

    estimate = (payload.get("modeled") or {}) if modeled else {}
    attribution = estimate.get("attribution") if isinstance(estimate, dict) else None
    if attribution:
        units = attribution[0].get("units", "")
        out.append(
            '<div class="pf-modeled"><p class="pf-eyebrow">Modeled estimate, not a measurement</p>'
            "<p>A simple statistical model splits the yield shortfall into weather, the field "
            f"itself, and what's left unexplained. Units: {escape(units)}.</p>"
            + _table([{k: v for k, v in row.items() if k != "units"} for row in attribution])
            + "</div>"
        )
    return "".join(out)


def _source_html(result: AnswerResult) -> str:
    rows: list[tuple[str, str]] = []
    if result.query is not None:
        rows.append(("Question type", escape(result.query.intent.value.replace("_", " "))))
    if result.server and result.tool:
        rows.append(("Looked up by", f"<code>{escape(result.server)}</code> &rarr; "
                                     f"<code>{escape(result.tool)}</code>"))
    if result.tool_args:
        args = ", ".join(f"{k} = {v}" for k, v in result.tool_args.items())
        rows.append(("With", escape(args)))
    prov = (result.payload or {}).get("provenance") or {}
    if prov.get("data_dir"):
        rows.append(("Farm folder", f"<code>{escape(_folder_label(prov['data_dir']))}</code>"))
    if result.records:
        n_files = len(result.records)
        rows.append(
            ("Records behind this answer", f"{n_files:,} file{'s' if n_files != 1 else ''} and tabs")
        )
    if prov.get("source_file_count") is not None:
        rows.append(
            (
                "Whole farm loaded",
                f"{prov['source_file_count']:,} files and tabs, every field and season",
            )
        )
    if prov.get("built_at"):
        built = escape(str(prov["built_at"])[:19].replace("T", " "))
        rows.append(("Snapshot built", f"{built} UTC"))
    if not rows:
        return _EMPTY_SOURCE
    body = "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in rows)
    return (
        f'<dl class="pf-figures pf-source">{body}</dl>'
        + _records_html(result.records)
        + '<p class="pf-muted">Nothing left this computer. Every question is also written to '
        "<code>data/audit.jsonl</code>.</p>"
    )


def _folder_label(data_dir: str) -> str:
    """The farm's folder as a grower would find it: relative to the project
    folder when it's inside it, with a trailing slash."""
    path = Path(data_dir)
    try:
        path = path.relative_to(_REPO_ROOT)
    except ValueError:
        pass
    return f"{path.as_posix()}/"


def _records_html(records: list[dict] | None) -> str:
    """ "Show the records": every file and spreadsheet tab the lookup read,
    so a grower can open it and check the answer by hand."""
    if not records:
        return ""
    body = "".join(
        "<tr>"
        f"<td><code>{escape(r['path'])}</code>"
        + (f" &middot; tab <strong>{escape(r['tab'])}</strong>" if r.get("tab") else "")
        + "</td>"
        f'<td class="num">{escape(r["count_text"])}</td>'
        f"<td>{escape(r.get('which') or 'all of it')}</td>"
        "</tr>"
        for r in records
    )
    return (
        '<details class="pf-records"><summary>Show the records</summary>'
        '<p class="pf-muted">Open these in the farm folder above to check the answer by hand. '
        "They're your own files, unchanged.</p>"
        '<div class="pf-table-wrap"><table class="pf-table">'
        "<thead><tr><th>File</th><th>Rows used</th><th>Which ones</th></tr></thead>"
        f"<tbody>{body}</tbody></table></div></details>"
    )


def _checks_summary(result: AnswerResult) -> tuple[str, str, bool]:
    """(summary, tone, open) for the folded "How we checked it" panel."""
    n = result.narration
    if not result.ok or n is None:
        return "Nothing to check", "muted", False
    if n.context:
        tries = len(n.rejected_texts) + 1
        on_try = f" on try {tries}" if tries > 1 else ""
        return f"All {len(CHECKS)} passed{on_try} \u00b7 AI sentence shown", "ok", False
    if n.rejected_texts:
        failed = len(set(n.failed_checks[-1])) if n.failed_checks else 1
        return f"{failed} of {len(CHECKS)} failed", "warn", True
    return "The AI added nothing", "muted", False


def _figures_summary(result: AnswerResult) -> tuple[str, str]:
    """(summary, tone) for the folded "The numbers behind it" panel."""
    payload = result.payload
    if not payload or "error" in payload:
        return "No figures looked up", "muted"
    figures = len(_scalar_rows(payload))
    tables = sum(
        1
        for k, v in payload.items()
        if k not in _HIDDEN_KEYS
        and (
            (isinstance(v, list) and v and isinstance(v[0], dict))
            or (isinstance(v, dict) and v and all(isinstance(x, dict) for x in v.values()))
        )
    )
    parts = []
    if figures:
        parts.append(f"{figures} figure{'s' if figures != 1 else ''}")
    if tables:
        parts.append(f"{tables} table{'s' if tables != 1 else ''}")
    modeled = payload.get("modeled") or {}
    if isinstance(modeled, dict) and modeled.get("attribution"):
        parts.append("1 modeled estimate")
    flagged = _is_flagged(payload) or any(
        isinstance(v, list) and any(isinstance(r, dict) and _is_flagged(r) for r in v)
        for v in payload.values()
    )
    if flagged:
        parts.append("something flagged")
    return " \u00b7 ".join(parts) or "No figures looked up", "warn" if flagged else "ok"


def build_view(result: AnswerResult) -> AnswerView:
    checks_summary, checks_tone, checks_open = _checks_summary(result)
    figures_summary, figures_tone = _figures_summary(result)
    return AnswerView(
        answer_html=_answer_html(result),
        checks_html=_checks_html(result),
        figures_html=_figures_html(result),
        source_html=_source_html(result),
        checks_summary=checks_summary,
        checks_tone=checks_tone,
        checks_open=checks_open,
        figures_summary=figures_summary,
        figures_tone=figures_tone,
    )


def _fold(
    title: str, icon: str, sub: str, summary: str, tone: str, body: str, open_: bool
) -> str:
    return (
        f'<details class="pf-fold"{" open" if open_ else ""}>'
        f'<summary><span class="pf-fold-title">{icon_svg(icon)}{escape(title)}</span>'
        f'<span class="pf-fold-chip pf-tone-{escape(tone)}">{escape(summary)}</span></summary>'
        + (f'<p class="pf-h-sub">{escape(sub)}</p>' if sub else "")
        + f"{body}</details>"
    )


def checks_panel_html(view: AnswerView) -> str:
    """ "How we checked it", folded to one line; open when a check failed."""
    # The "every one of these" line only where there is a list to point at.
    has_list = 'class="pf-checks"' in view.checks_html and "pf-struck" not in view.checks_html
    return _fold(
        "How we checked it",
        "shield-check",
        "The AI's sentence is shown only if it passes every one of these." if has_list else "",
        view.checks_summary,
        view.checks_tone,
        view.checks_html,
        view.checks_open,
    )


def numbers_panel_html(view: AnswerView) -> str:
    """ "The numbers behind it" with "Where it came from" inside, folded."""
    body = (
        view.figures_html
        + '<details class="pf-records pf-where"><summary>Where it came from</summary>'
        + view.source_html
        + "</details>"
    )
    return _fold(
        "The numbers behind it",
        "table",
        "Straight from your records, no AI involved.",
        view.figures_summary,
        view.figures_tone,
        body,
        False,
    )


def with_farm(view: AnswerView, farm: Farm) -> AnswerView:
    """Marks the answer with the farm whose records it came from. The farm
    switch at the top of the page shows which farm is picked, so the mark
    is an attribute on the card, not another badge to read."""
    html = view.answer_html
    if html.startswith("<div"):
        html = f'<div data-farm="{escape(farm.key)}"' + html[len("<div"):]
    return dataclass_replace(view, answer_html=html)
