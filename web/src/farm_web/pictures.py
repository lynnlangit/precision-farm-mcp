"""The answer's headline and its one big picture.

Both are written and drawn by code from the same figures as the calculated
sentence under them (the lookup's payload and field_map's seasons), never by
the AI. Pure functions with no Gradio import, like view.py.

Colour carries one meaning here: red is only the point of the answer (the
year that stands out, the seasons that lost money on a bad field); every
other mark is the same quiet tan.

Every string from the records goes through html.escape.
"""

from __future__ import annotations

from html import escape

from farm_model.query_schema import FollowUpContext, QueryIntent

from . import charts
from .charts import money
from .farmmap import season_question

HISTORY_INTENTS = frozenset({QueryIntent.BAD_FIELD_OR_BAD_YEAR, QueryIntent.EXPLAIN_SHORTFALL})


def _count(n: int, one: str, many: str | None = None) -> str:
    return f"{n:,} {one if n == 1 else many or one + 's'}"


# -- the headline --------------------------------------------------------------


def _verdict_headline(p: dict) -> str | None:
    evidence = p.get("evidence") or {}
    verdict = p.get("verdict")
    if verdict == "bad_field":
        return "Bad field, not a bad year"
    if verdict == "bad_year":
        many = len(evidence.get("outlier_seasons") or ()) > 1
        return "Bad years, not a bad field" if many else "Bad year, not a bad field"
    if verdict == "consistently_profitable":
        losses, total = evidence.get("num_loss_seasons"), evidence.get("num_seasons")
        if losses == 0:
            return "Made money every season"
        if losses and total:
            return f"Lost money in {losses} of {total} seasons"
        return "Not a bad field, no standout bad year"
    return "Not enough records to tell"


def _ranking_headline(p: dict) -> str | None:
    made = sum(1 for r in p.get("results") or () if r.get("total_profit", 0) > 0)
    return f"{_count(made, 'field')} made money" if made else "No field made money"


def _zone_headline(p: dict) -> str | None:
    available = [z for z in p.get("zones") or () if z.get("available")]
    losing = [z for z in available if (z.get("profit") or 0) < 0]
    if not available:
        return "Not enough yield readings to tell"
    if not losing:
        return "No part of it lost money"
    return f"{len(losing)} of {_count(len(available), 'zone')} lost money"


def _yield_headline(p: dict) -> str | None:
    if p.get("monitor_total_bu") is None:
        return "No yield monitor total to compare"
    if p.get("totals_discrepancy"):
        return "The totals don\u2019t agree"
    if p.get("coverage_gap_flagged"):
        return "The totals agree, but there\u2019s a gap"
    return "The totals agree"


def _cost_headline(p: dict) -> str | None:
    results = p.get("results") or []
    flagged = [str(r.get("line_item")) for r in results if r.get("outlier_flagged")]
    if not results:
        return "Nothing to compare"
    if not flagged:
        return "The costs look right"
    return f"{' and '.join(flagged).capitalize()} cost doesn\u2019t look right"


def _weather_headline(p: dict) -> str | None:
    pct = p.get("pct_vs_farm_average")
    if pct is None:
        return None
    if pct == 0:
        return "About average rain"
    return f"{abs(pct)}% {'less' if pct < 0 else 'more'} rain than average"


def _soil_headline(p: dict) -> str | None:
    awc = p.get("awc_in")
    return f"Holds {awc:g} inches of water" if awc is not None else None


def _name_headline(p: dict) -> str | None:
    name = p.get("canonical_boundary_name")
    return f"That\u2019s {name}" if name else None


def _inputs_headline(p: dict) -> str | None:
    if not p.get("logged"):
        return "No log for that season"
    n = len(p.get("applied_inputs") or ())
    return f"{_count(n, 'input')} went on" if n else "Nothing in the log"


def _nitrogen_headline(p: dict) -> str | None:
    # Within one crop only: corn and soybeans are meant to differ. The crop
    # with the widest spread is the one worth a headline.
    by_crop = {
        crop: c for crop, c in (p.get("nitrogen_by_crop") or {}).items()
        if c.get("num_seasons", 0) >= 2
    }
    if not by_crop:
        return f"{_count(len(p.get('nitrogen_by_season') or ()), 'season')} of nitrogen on record"
    crop, widest = max(by_crop.items(), key=lambda kv: kv[1]["spread_lb_n_ac"])
    if widest["spread_lb_n_ac"] == 0:
        return "The same nitrogen every year"
    return f"{crop.capitalize()} years differ by {widest['spread_lb_n_ac']:g} lb"


def _herbicide_headline(p: dict) -> str | None:
    if not p.get("robot_seasons"):
        return "No weeding robot ran here"
    c = p.get("comparison") or {}
    used = c.get("robot_used")
    if used == "the same":
        return "The same herbicide as the sprayer"
    if used and c.get("pct_difference") is not None:
        return f"{c['pct_difference']}% {used} herbicide"
    return "No sprayer season to compare"


def _unprofitable_acres_headline(p: dict) -> str | None:
    examined, lost = p.get("acres_examined") or 0, p.get("acres_unprofitable") or 0
    return f"{lost:,.0f} of {examined:,.0f} acres lost money" if examined else None


_HEADLINES = {
    QueryIntent.BAD_FIELD_OR_BAD_YEAR: _verdict_headline,
    QueryIntent.EXPLAIN_SHORTFALL: _verdict_headline,
    QueryIntent.WHICH_FIELDS_MADE_MONEY: _ranking_headline,
    QueryIntent.ZONE_PROFITABILITY: _zone_headline,
    QueryIntent.UNPROFITABLE_ZONES_IN_PROFITABLE_FIELDS: _unprofitable_acres_headline,
    QueryIntent.YIELD_RECONCILIATION: _yield_headline,
    QueryIntent.COST_RECONCILIATION: _cost_headline,
    QueryIntent.SEASON_WEATHER: _weather_headline,
    QueryIntent.FIELD_SOIL: _soil_headline,
    QueryIntent.RESOLVE_FIELD_NAME: _name_headline,
    QueryIntent.APPLIED_INPUTS: _inputs_headline,
    QueryIntent.NITROGEN_HISTORY: _nitrogen_headline,
    QueryIntent.HERBICIDE_HISTORY: _herbicide_headline,
}


def headline(intent: QueryIntent | None, payload: dict | None, asked: str | None = None) -> str | None:
    """The answer in a few words, or None when there's nothing short and
    true to say (the sentence then leads by itself). Plain text: the caller
    escapes it. `asked` is the name being looked up, for a question about
    what a name refers to."""
    write = _HEADLINES.get(intent)
    if write is None or not payload or "error" in payload:
        return None
    found = write(payload)
    if intent is QueryIntent.RESOLVE_FIELD_NAME and found and asked:
        name = payload["canonical_boundary_name"]
        if asked.strip().lower() != name.lower():
            return f"\u201c{asked.strip()}\u201d is {name}"
    return found


# -- profit by season ------------------------------------------------------------

_W, _H = 1216, 314
_H_SHORT = 262  # when the "we stopped the AI's sentence" warning needs a line
_LEFT, _RIGHT, _TOP, _BOTTOM = 8, 150, 38, 30
_LABEL = 17  # room for a value under a bar that goes down
_NOTE_W = 400  # room the note beside the standout year needs


def _bar_path(x0: float, x1: float, zero: float, h: float, up: bool) -> str:
    """A bar standing on (or hanging from) the $0 line, its far end rounded."""
    r = min(4.0, h)
    s = -1 if up else 1
    far, near = zero + s * h, zero + s * (h - r)
    return (
        f"M{x0:.1f},{zero:.1f}V{near:.1f}Q{x0:.1f},{far:.1f} {x0 + r:.1f},{far:.1f}"
        f"H{x1 - r:.1f}Q{x1:.1f},{far:.1f} {x1:.1f},{near:.1f}V{zero:.1f}Z"
    )


def _standouts(payload: dict) -> set[int]:
    """The seasons the answer is about: the outlier year or years, or every
    losing season on a bad field."""
    evidence = payload.get("evidence") or {}
    if payload.get("verdict") == "bad_field":
        return set(evidence.get("seasons_with_loss") or ())
    return set(evidence.get("outlier_seasons") or ())


def _year_result(season: int, profit: float) -> str:
    if round(profit) < 0:
        return f"{season} lost ${abs(profit):,.0f} an acre"
    return f"{season} made only ${profit:,.0f} an acre"


def season_chart_html(
    payload: dict, selected: dict | None, context: FollowUpContext | None = None,
    short: bool = False,
) -> str:
    """Profit per acre, one bar per season, with the season or seasons the
    answer is about in red and the field's middle year as a dotted line.
    Clicking a bar asks about that year, as a click on the map does."""
    seasons = (selected or {}).get("seasons") or []
    if not seasons:
        return ""
    name = selected["name"]
    height = _H_SHORT if short else _H
    red = _standouts(payload)
    median = (payload.get("evidence") or {}).get("median_profit_per_acre")
    profits = [s["profit_per_acre"] for s in seasons]
    high, low = max(0.0, *profits, median or 0.0), min(0.0, *profits, median or 0.0)
    below = _LABEL if low < 0 else 0
    scale = (height - _TOP - _BOTTOM - below) / ((high - low) or 1.0)
    zero = _TOP + high * scale
    col = (_W - _LEFT - _RIGHT) / len(seasons)
    bar = min(74.0, col * 0.62)

    note, note_line = _note(payload, seasons, red, col, bar, zero, scale)
    bars, labels = [], []
    for i, s in enumerate(seasons):
        season, p = s["season"], s["profit_per_acre"]
        x = _LEFT + col * (i + 0.5)
        h = max(1.5, abs(p) * scale)
        up = p >= 0
        cls = " pf-pic-red" if season in red else ""
        crop = f", {s['crop'].lower()}" if s.get("crop") else ""
        tip = f"{season}{crop}: {money(p)} an acre. Click to look inside the field that year."
        bars.append(
            f'<g class="pf-pic-bar{cls}" tabindex="0" role="button" data-season="{season}" '
            f'data-ask="{escape(season_question(name, season, context))}">'
            f"<title>{escape(tip)}</title>"
            # The whole column is the click target, not only a short bar.
            f'<rect class="pf-pic-hit" x="{x - col / 2:.1f}" y="0" width="{col:.1f}" height="{height}"/>'
            f'<path d="{_bar_path(x - bar / 2, x + bar / 2, zero, h, up)}"/></g>'
        )
        y = zero - h - 7 if up else zero + h + 16
        if not (note and season in red):  # the note beside the bar says it
            labels.append(f'<text class="pf-pic-value{cls}" x="{x:.1f}" y="{y:.1f}">{money(p)}</text>')
        labels.append(
            f'<text class="pf-pic-year{cls}" x="{x:.1f}" y="{height - 6}">{season}</text>'
        )

    end = _W - _RIGHT + 4
    lines = f'<line class="pf-pic-zero" x1="{_LEFT}" x2="{end}" y1="{zero:.1f}" y2="{zero:.1f}"/>'
    side = _W - _RIGHT + 12
    zero_y = zero + 5
    if median is not None:
        my = zero - median * scale
        lines += (
            f'<line class="pf-pic-median" x1="{_LEFT}" x2="{end}" y1="{my:.1f}" y2="{my:.1f}"/>'
        )
        verb = "made" if round(median) >= 0 else "lost"
        labels.append(
            f'<text class="pf-pic-side pf-pic-strong" x="{side}" y="{my - 3:.1f}">Middle year</text>'
            f'<text class="pf-pic-side" x="{side}" y="{my + 15:.1f}">'
            f"{verb} ${abs(median):,.0f}</text>"
        )
        # Keep "$0" clear of the two lines about the middle year.
        if -20 < zero_y - my < 34:
            zero_y = my + 34 if median >= 0 else my - 20
    labels.append(f'<text class="pf-pic-side pf-pic-soft" x="{side}" y="{zero_y:.1f}">$0</text>')

    return (
        '<div class="pf-picture pf-pic-seasons">'
        f'<p class="pf-pic-title">Profit per acre, by season{note_line}</p>'
        f'<svg viewBox="0 0 {_W} {height}" xmlns="http://www.w3.org/2000/svg" role="group" '
        f'aria-label="{escape(name)}, profit per acre by season">'
        f'{"".join(bars)}{lines}{"".join(labels)}{note}</svg></div>'
    )


def _note(
    payload: dict, seasons: list[dict], red: set[int], col: float, bar: float,
    zero: float, scale: float,
) -> tuple[str, str]:
    """(words inside the chart, words beside its title): the point of the
    picture. One standout year is named beside its own bar when the space
    under the $0 line there is empty; anything else goes by the title."""
    if not red:
        return "", ""
    if payload.get("verdict") == "bad_field":
        text = f"Lost money in {len(red)} of {len(seasons)} seasons"
        return "", f' <strong class="pf-pic-point">{text}</strong>'
    shown = [(i, s) for i, s in enumerate(seasons) if s["season"] in red]
    if len(shown) == 1:
        i, s = shown[0]
        p = s["profit_per_acre"]
        text = _year_result(s["season"], p)
        depth = -p * scale
        reach = int(_NOTE_W // col) + 1
        after, before = seasons[i + 1 : i + 1 + reach], seasons[max(0, i - reach) : i]
        if depth >= 48:
            x = _LEFT + col * (i + 0.5)
            free = {
                "start": len(after) == reach and all(o["profit_per_acre"] >= 0 for o in after),
                "end": len(before) == reach and all(o["profit_per_acre"] >= 0 for o in before),
            }
            anchor = next((a for a, ok in free.items() if ok), None)
            if anchor:
                nx = x + (bar / 2 + 18) * (1 if anchor == "start" else -1)
                ny = zero + depth
                return (
                    f'<text class="pf-pic-note" text-anchor="{anchor}" x="{nx:.1f}" '
                    f'y="{ny - 24:.1f}">{text}</text>'
                    f'<text class="pf-pic-note-sub" text-anchor="{anchor}" x="{nx:.1f}" '
                    f'y="{ny - 3:.1f}">The year that stands out from the rest</text>'
                ), ""
        return "", f' <strong class="pf-pic-point">{text}</strong>'
    years = " and ".join(str(s["season"]) for _, s in shown) if len(shown) == 2 else ", ".join(
        str(s["season"]) for _, s in shown
    )
    return "", f' <strong class="pf-pic-point">{years} stand out from the rest</strong>'


_CHARTS = {
    QueryIntent.ZONE_PROFITABILITY: charts.zones_html,
    QueryIntent.UNPROFITABLE_ZONES_IN_PROFITABLE_FIELDS: charts.acres_html,
    QueryIntent.YIELD_RECONCILIATION: charts.yield_html,
    QueryIntent.COST_RECONCILIATION: charts.cost_html,
    QueryIntent.SEASON_WEATHER: charts.weather_html,
    QueryIntent.FIELD_SOIL: charts.soil_html,
    QueryIntent.APPLIED_INPUTS: charts.inputs_html,
    QueryIntent.NITROGEN_HISTORY: charts.nitrogen_html,
    QueryIntent.HERBICIDE_HISTORY: charts.herbicide_html,
}


def picture_html(
    intent: QueryIntent | None,
    payload: dict | None,
    field_map: dict | None,
    context: FollowUpContext | None = None,
    short: bool = False,
) -> str:
    """The answer's picture, or "" when there is nothing to draw (the card
    then shows its key figures instead)."""
    if not payload or "error" in payload:
        return ""
    if intent in HISTORY_INTENTS:
        return season_chart_html(payload, (field_map or {}).get("selected"), context, short)
    if intent is QueryIntent.WHICH_FIELDS_MADE_MONEY:
        return charts.ranking_html(payload, context, short)
    draw = _CHARTS.get(intent)
    return draw(payload, short) if draw else ""
