"""The pictures for every kind of question that isn't "bad field or bad
year?" (that one is pictures.season_chart_html).

Each takes the lookup's payload and returns finished HTML, or "" when the
payload has nothing to draw; the card then shows its figures instead. Like
the profit picture they are drawn by code from the same figures as the
calculated sentence, never by the AI, and use colour the same way:

- red: the point of the answer when something is wrong (a zone that lost
  money, the gap between two records that should match, a dry season)
- dark: what was asked about, when nothing is wrong
- tan: everything it is compared with
"""

from __future__ import annotations

from html import escape

from farm_model.query_schema import FollowUpContext

from .farmmap import crop_name, field_question

WIDTH = 1216
_MM_PER_INCH = 25.4
_CHAR = 7.6  # px, the average width of a letter in the pictures' 15px type


def money(value: float) -> str:
    sign = "\u2212" if round(value) < 0 else ""
    return f"{sign}${abs(value):,.0f}"


def frame(kind: str, title: str, height: float, body: str, point: str = "", wrong: bool = True) -> str:
    """The picture's title line (with the point of it beside the title, when
    the chart itself doesn't say it, in red when something is `wrong`) over
    an SVG `height` units tall."""
    cls = "pf-pic-point" if wrong else "pf-pic-point pf-pic-dark"
    said = f' <strong class="{cls}">{escape(point)}</strong>' if point else ""
    return (
        f'<div class="pf-picture pf-pic-{kind}"><p class="pf-pic-title">{escape(title)}{said}</p>'
        f'<svg viewBox="0 0 {WIDTH} {height:.0f}" style="max-height:{height:.0f}px" '
        f'xmlns="http://www.w3.org/2000/svg" role="group" aria-label="{escape(title)}">{body}</svg></div>'
    )


def _text(x: float, y: float, text: str, cls: str = "", anchor: str = "start") -> str:
    return f'<text class="{cls}" x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}">{escape(text)}</text>'


def _hbar(x0: float, x1: float, y: float, h: float, cls: str = "", tip: str = "") -> str:
    x0, x1 = min(x0, x1), max(x0, x1)
    title = f"<title>{escape(tip)}</title>" if tip else ""
    return (
        f'<rect class="pf-pic-mark {cls}" x="{x0:.1f}" y="{y:.1f}" width="{max(1.5, x1 - x0):.1f}" '
        f'height="{h:.1f}" rx="3">{title}</rect>'
    )


def _span(seasons: list[int]) -> str:
    if len(seasons) > 2 and seasons[-1] - seasons[0] == len(seasons) - 1:
        return f"{seasons[0]} to {seasons[-1]}"
    return " and ".join(str(s) for s in seasons) if len(seasons) < 3 else ", ".join(map(str, seasons))


# -- which fields made money ---------------------------------------------------


def ranking_html(p: dict, context: FollowUpContext | None = None, short: bool = False) -> str:
    """One bar per field, the biggest profit first; a loss goes left, in red."""
    rows = p.get("results") or []
    if not rows:
        return ""
    seasons = sorted({s for r in rows for s in r["seasons"]})
    step = min(34.0, (262 if short else 300) / len(rows))
    names = [
        # A field farmed under this name for only some of the seasons (it was
        # split or merged) says which: its total isn't a like-for-like one.
        r["display_name"] + ("" if len(r["seasons"]) == len(seasons) else f" ({_span(r['seasons'])} only)")
        for r in rows
    ]
    left = min(400.0, max(len(n) for n in names) * _CHAR + 18)
    high = max(0.0, *(r["total_profit"] for r in rows))
    low = min(0.0, *(r["total_profit"] for r in rows))
    room = WIDTH - left - 90 - (90 if low < 0 else 0)
    scale = room / ((high - low) or 1.0)
    zero = left + (90 if low < 0 else 0) - low * scale
    out = []
    for i, (r, name) in enumerate(zip(rows, names, strict=True)):
        v, y = r["total_profit"], i * step
        lost = v < 0
        mid = y + step / 2 + 5
        end = zero + v * scale
        out.append(
            f'<g class="pf-pic-row" tabindex="0" role="button" data-value="{v}" '
            f'data-ask="{escape(field_question(r["display_name"], context))}">'
            f"<title>{escape(name)}: {money(v)}. Click to ask about it.</title>"
            f'<rect class="pf-pic-hit" x="0" y="{y:.1f}" width="{WIDTH}" height="{step:.1f}"/>'
            + _text(left - 14, mid, name, "", "end")
            + _hbar(zero, end, y + step * 0.14, step * 0.72, "pf-pic-red" if lost else "")
            + _text(end + (-8 if lost else 8), mid, money(v), "pf-pic-num" + (" pf-pic-red" if lost else ""),
                    "end" if lost else "start")
            + "</g>"
        )
    height = step * len(rows)
    out.append(f'<line class="pf-pic-zero" x1="{zero:.1f}" x2="{zero:.1f}" y1="0" y2="{height:.0f}"/>')
    return frame("ranking", f"Profit by field, {_span(seasons)}", height, "".join(out))


# -- columns: zones, nitrogen, herbicide ----------------------------------------


def _columns(items: list[dict], height: float, right: float = 150, line: tuple | None = None) -> str:
    """Upright bars from $0 (or 0). Each item: value (None = no bar), text
    (over the bar), label and sub (under it), cls, tip, and gap (extra room
    before it, to set groups apart). `line` is (value, name, words)."""
    top, bottom = 26, 48
    values = [i["value"] for i in items if i["value"] is not None] + ([line[0]] if line else [])
    high, low = max(0.0, *values), min(0.0, *values)
    scale = (height - top - bottom - (18 if low < 0 else 0)) / ((high - low) or 1.0)
    zero = top + high * scale
    units = sum(1 + i.get("gap", 0) for i in items)
    col = min(230.0, (WIDTH - right - 8) / units)
    bar = min(120.0, col * 0.62)
    out, x = [], 8.0
    for i in items:
        x += i.get("gap", 0) * col
        cx, v, cls = x + col / 2, i["value"], i.get("cls", "")
        if v is None:
            out.append(_text(cx, zero - 8, i["text"], "pf-pic-soft", "middle"))
        else:
            far = zero - v * scale
            out.append(
                f'<rect class="pf-pic-mark {cls}" data-value="{v}" x="{cx - bar / 2:.1f}" y="{min(zero, far):.1f}" '
                f'width="{bar:.1f}" height="{max(1.5, abs(v) * scale):.1f}" rx="3">'
                f"<title>{escape(i.get('tip') or i['text'])}</title></rect>"
            )
            out.append(_text(cx, far - 7 if v >= 0 else far + 16, i["text"], f"pf-pic-value {cls}", "middle"))
        out.append(_text(cx, height - 26, i["label"], f"pf-pic-year {cls}", "middle"))
        out.append(_text(cx, height - 7, i.get("sub", ""), "pf-pic-soft", "middle"))
        x += col
    end = x + 4
    out.append(f'<line class="pf-pic-zero" x1="8" x2="{end:.1f}" y1="{zero:.1f}" y2="{zero:.1f}"/>')
    if line:
        y = zero - line[0] * scale
        out.append(f'<line class="pf-pic-median" x1="8" x2="{end:.1f}" y1="{y:.1f}" y2="{y:.1f}"/>')
        out.append(_text(end + 8, y - 3, line[1], "pf-pic-strong"))
        out.append(_text(end + 8, y + 15, line[2]))
    return "".join(out)


# zone_profitability numbers the quarters from the south-west corner,
# west to east, then north.
_QUARTERS = ("southwest", "southeast", "northwest", "northeast")


def zones_html(p: dict, short: bool = False) -> str:
    zones = p.get("zones") or []
    if not any(z.get("available") for z in zones):
        return ""
    items = []
    for z in zones:
        i, ok = z["zone_index"], z.get("available")
        v = z.get("profit") if ok else None
        items.append({
            "value": v,
            "text": money(v) if ok else "too few readings",
            "label": f"Zone {i}" + (f", {_QUARTERS[i]}" if len(zones) == 4 else ""),
            "sub": f"{z['yield_bu_ac']:,.0f} bu/ac" if ok else "",
            "cls": "pf-pic-red" if ok and v < 0 else "",
        })
    height = 250 if short else 300
    return frame("zones", f"Profit by part of the field, {p['season']}", height, _columns(items, height))


def nitrogen_html(p: dict, short: bool = False) -> str:
    """One bar per season, seasons of the same crop side by side: corn and
    soybeans are meant to differ, two corn years aren't."""
    rows = p.get("nitrogen_by_season") or []
    if not rows:
        return ""
    by_crop = p.get("nitrogen_by_crop") or {}
    # The crop with the widest spread first: the one the headline is about.
    crops = sorted({r["crop"] for r in rows}, key=lambda c: (
        -(by_crop.get(c, {}).get("num_seasons", 0) >= 2),
        -by_crop.get(c, {}).get("spread_lb_n_ac", 0), c))
    lead = by_crop.get(crops[0], {})
    differs = lead.get("num_seasons", 0) >= 2 and lead["spread_lb_n_ac"] > 0
    items = []
    for crop in crops:
        for k, r in enumerate(sorted((r for r in rows if r["crop"] == crop), key=lambda r: r["season"])):
            items.append({
                "value": r["n_lb_n_ac"], "text": f"{r['n_lb_n_ac']:g}", "label": str(r["season"]),
                "sub": crop_name(crop), "tip": f"{r['season']}: {r['n_lb_n_ac']:g} lb N/ac, {r['product']}",
                "gap": 0.5 if k == 0 and items else 0,
                "cls": "pf-pic-key" if differs and crop == crops[0] else "",
            })
    point = (
        f"{lead['spread_lb_n_ac']:g} lb between {lead['min_season']} and {lead['max_season']}" if differs else ""
    )
    height = 250 if short else 300
    return frame("nitrogen", "Nitrogen put on, lb N per acre", height, _columns(items, height), point,
                 wrong=False)


def herbicide_html(p: dict, short: bool = False) -> str:
    rows = p.get("herbicide_by_season") or []
    if not rows:
        return ""
    robots = set(p.get("robot_seasons") or ())
    items = [{
        "value": r["herbicide_qt_ac"], "text": f"{r['herbicide_qt_ac']:g}", "label": str(r["season"]),
        "sub": f"{'Robot' if r['season'] in robots else 'Sprayer'} \u00b7 {crop_name(r['crop']).lower()}",
        "cls": "pf-pic-key" if r["season"] in robots else "",
    } for r in rows]
    c = p.get("comparison") or {}
    line = None
    if c.get("sprayer_avg_qt_ac") is not None:
        line = (c["sprayer_avg_qt_ac"], "Sprayer average", f"{c['sprayer_avg_qt_ac']:g}, {c['crop']} years")
    height = 250 if short else 300
    return frame("herbicide", "Herbicide put on, quarts per acre of the whole field", height,
                 _columns(items, height, right=190, line=line))


# -- two records of the same thing -----------------------------------------------


def _pairs(groups: list[dict], short: bool) -> tuple[float, str]:
    """For each group, two bars that should be the same length. When they
    aren't, the part one has and the other doesn't is red: which record is
    wrong isn't known, only that they differ."""
    left, right = 250, 190
    most = max(v for g in groups for _, v, _ in g["bars"]) or 1.0
    scale = (WIDTH - left - right) / most
    thick = 34 if len(groups) > 1 else 52
    y, out = 6.0, []
    for g in groups:
        if g.get("name"):
            out.append(_text(0, y + thick + 9, g["name"], "pf-pic-strong pf-pic-big"))
        shared = min(v for _, v, _ in g["bars"])
        for label, v, text in g["bars"]:
            out.append(_text(left - 14, y + thick / 2 + 5, label, "", "end"))
            out.append(
                f'<g data-value="{v}">{_hbar(left, left + shared * scale, y, thick)}'
                + (_hbar(left + shared * scale, left + v * scale, y, thick, "pf-pic-red", g["apart"])
                   if g["flagged"] and v > shared else
                   _hbar(left, left + v * scale, y, thick))
                + "</g>"
            )
            out.append(_text(left + v * scale + 10, y + thick / 2 + 5, text, "pf-pic-num"))
            y += thick + 6
        y += 22
    return y - 22, "".join(out)


def yield_html(p: dict, short: bool = False) -> str:
    monitor, scale = p.get("monitor_total_bu"), p.get("scale_total_bu")
    if not monitor or not scale:
        return ""
    apart = f"{abs(monitor - scale):,.0f} bushels apart"
    height, body = _pairs([{
        "bars": [("Yield monitor", monitor, f"{monitor:,.0f} bu"), ("Scale tickets", scale, f"{scale:,.0f} bu")],
        "flagged": bool(p.get("totals_discrepancy")), "apart": apart,
    }], short)
    point = apart if p.get("totals_discrepancy") else (
        "Part of the field wasn\u2019t recorded" if p.get("coverage_gap_flagged") else "")
    return frame("pairs", f"Bushels harvested in {p['season']}, two records", height, body, point)


def cost_html(p: dict, short: bool = False) -> str:
    rows = [r for r in p.get("results") or []
            if r.get("ledger_cost_per_ac") is not None and r.get("as_applied_derived_cost_per_ac") is not None]
    if not rows:
        return ""
    groups, points = [], []
    for r in rows:
        ledger, log = r["ledger_cost_per_ac"], r["as_applied_derived_cost_per_ac"]
        apart = f"{str(r['line_item']).capitalize()}: ${abs(ledger - log):,.2f} an acre apart"
        if r.get("outlier_flagged"):
            points.append(apart)
        groups.append({
            "name": str(r["line_item"]).capitalize(), "flagged": bool(r.get("outlier_flagged")), "apart": apart,
            "bars": [("Cost ledger", ledger, f"${ledger:,.2f}"), ("Field log", log, f"${log:,.2f}")],
        })
    height, body = _pairs(groups, short)
    return frame("pairs", f"Cost per acre in {rows[0]['season']}, two records", height, body, "; ".join(points))


# -- rain, soil ----------------------------------------------------------------------


def _rain(mm: float) -> str:
    return f"{mm:,.1f} mm ({mm / _MM_PER_INCH:.1f} in)"


def weather_html(p: dict, short: bool = False) -> str:
    rain, average, need = (p.get(k) for k in ("total_precip_mm", "farm_average_precip_mm", "crop_water_need_mm"))
    if rain is None or average is None:
        return ""
    dry = (p.get("pct_vs_farm_average") or 0) < 0 and (p.get("precip_short_of_need_mm") or 0) > 0
    rows = [(str(p["season"]), rain, "pf-pic-red" if dry else "pf-pic-key"),
            (f"Average of {p['num_seasons_compared']} seasons", average, "")]
    left, right = 250, 190
    scale = (WIDTH - left - right) / max(rain, average, need or 0)
    out = []
    top = 30 if need else 4
    for i, (label, v, cls) in enumerate(rows):
        y = top + i * 62
        out.append(_text(left - 14, y + 31, label, cls and "pf-pic-strong", "end"))
        out.append(f'<g data-value="{v}">{_hbar(left, left + v * scale, y, 52, cls)}</g>')
        # The words go inside the bar when the dotted line would run through them.
        end, words = left + v * scale, _rain(v)
        crossed = need and end < left + need * scale < end + 20 + len(words) * _CHAR
        out.append(_text(end + (-12 if crossed else 10), y + 31, words, "pf-pic-num",
                         "end" if crossed else "start"))
    height = top + 2 * 62
    if need:
        x = left + need * scale
        out.insert(0, f'<line class="pf-pic-median" x1="{x:.1f}" x2="{x:.1f}" y1="22" y2="{height:.0f}"/>')
        out.append(_text(x, 14, f"A crop needs {need:,.0f} mm ({need / _MM_PER_INCH:.1f} in)", "pf-pic-strong", "end"))
    return frame("weather", "Rain, May to September", height, "".join(out))


def soil_html(p: dict, short: bool = False) -> str:
    """Where this field sits between the farm's lowest and highest."""
    here, low, high = (p.get(k) for k in ("awc_in", "farm_min_awc_in", "farm_max_awc_in"))
    if here is None or low is None or high is None or high <= low:
        return ""
    # From 0, so a field that holds twice the water sits twice as far along.
    left, scale, y = 8, (WIDTH - 260) / max(high, here), 92
    at = {k: left + v * scale for k, v in (("here", here), ("low", low), ("high", high))}
    name = p.get("field_name") or "This field"
    out = [
        f'<line class="pf-pic-track" x1="{left}" x2="{max(at["high"], at["here"]):.1f}" y1="{y}" y2="{y}"/>',
        f'<line class="pf-pic-range" x1="{at["low"]:.1f}" x2="{at["high"]:.1f}" y1="{y}" y2="{y}"/>',
        _text(left, y + 34, "0 in", "pf-pic-soft"),
    ]
    words = f"{here:g} in"
    for key, field, what in (("low", "min_field_name", "lowest on the farm"),
                             ("high", "max_field_name", "highest on the farm")):
        value = low if key == "low" else high
        if p.get(field) == name or value == here:
            words += f", the {what}"
            continue
        out.append(f'<circle class="pf-pic-mark" data-value="{value}" cx="{at[key]:.1f}" cy="{y}" r="11"/>')
        out.append(_text(at[key], y + 34, f"{p.get(field)}, {value:g} in", "", "middle"))
        out.append(_text(at[key], y + 53, what.capitalize(), "pf-pic-soft", "middle"))
    out.append(f'<circle class="pf-pic-mark pf-pic-key" data-value="{here}" cx="{at["here"]:.1f}" cy="{y}" r="17"/>')
    out.append(_text(at["here"], y - 50, name, "pf-pic-note pf-pic-dark", "middle"))
    out.append(_text(at["here"], y - 28, words, "pf-pic-strong", "middle"))
    return frame("soil", "Water the soil can hold for a crop, in inches", y + 62, "".join(out))


# -- a short list, not a chart ---------------------------------------------------------


def inputs_html(p: dict, short: bool = False) -> str:
    rows = p.get("applied_inputs") or []
    if not rows:
        return ""
    items = "".join(
        f"<li><span>{escape(str(r['input']).capitalize())}</span>"
        f"<strong>{r['rate']:,g} {escape(str(r['unit']))}</strong>"
        f"<small>{escape(str(r['product']))}"
        + (f" \u00b7 logged as {r['as_logged_rate']:,g} {escape(str(r['as_logged_unit']))}"
           if r.get("converted") else "")
        + "</small></li>"
        for r in rows
    )
    return (
        f'<div class="pf-picture pf-pic-inputs"><p class="pf-pic-title">On {escape(crop_name(p.get("crop")).lower())}'
        f' in {p["season"]}, from the field log</p><ul>{items}</ul></div>'
    )


def acres_html(p: dict, short: bool = False) -> str:
    total, lost = p.get("acres_examined") or 0, p.get("acres_unprofitable") or 0
    if not total:
        return ""
    x = WIDTH * lost / total
    body = (
        f'<g data-value="{total}">{_hbar(0, WIDTH, 6, 60)}</g>'
        f'<g data-value="{lost}">{_hbar(0, x, 6, 60, "pf-pic-red")}</g>'
        + _text(0, 92, f"{lost:,.1f} acres lost money", "pf-pic-num pf-pic-red")
        + _text(WIDTH, 92, f"{total:,.1f} acres looked at", "", "end")
    )
    return frame("acres", f"Acres in fields that made money, {_span(p['seasons_examined'])}", 100, body)
