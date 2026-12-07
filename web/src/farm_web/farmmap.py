"""The farm map beside every answer: the picture first, the text second.

Drawn here, in code, from field-registry.field_map (boundary files and
yield-monitor readings) -- never by the AI, and nothing on it is a sentence
the AI wrote. Every field is a link: clicking one asks the question being
talked about (what was applied in 2023, say) about that field instead, or
"bad field or bad year?" when there is none; clicking a year in the season
strip asks it about that year (see farm_host.followups.map_question). The
page script (MAP_CLICK_JS) puts
the question in the box and asks it, the same as an example button.
"""

from __future__ import annotations

import math
from html import escape

from farm_host.followups import map_question
from farm_model.query_schema import FollowUpContext

MAP_WIDTH = 560
_PAD = 26
_MAX_HEIGHT = 420

# Shown on the map card when there's nothing to draw (servers still starting).
EMPTY_MAP_HTML = (
    '<div class="pf-map-card pf-map-empty"><p class="pf-eyebrow">Your farm</p>'
    '<p class="pf-muted">The map appears once your records are loaded.</p></div>'
)


def field_question(name: str, context: FollowUpContext | None = None) -> str:
    """What clicking a field asks: the question being talked about, about
    that field (see farm_host.followups.map_question)."""
    return map_question(context, name)


def season_question(name: str, season: int, context: FollowUpContext | None = None) -> str:
    """What clicking a year on the season strip asks, about that year."""
    return map_question(context, name, season)


def _yield_colour(value: float, lo: float, hi: float) -> str:
    """Low readings red, middle amber, high green -- relative to this field
    and season, so a dry year's field still shows where it did best."""
    t = 0.5 if hi <= lo else max(0.0, min(1.0, (value - lo) / (hi - lo)))
    stops = ((0.0, (178, 58, 44)), (0.5, (214, 164, 58)), (1.0, (74, 140, 60)))
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        if t <= t1:
            f = (t - t0) / (t1 - t0)
            r, g, b = (round(a + (b_ - a) * f) for a, b_ in zip(c0, c1))
            return f"rgb({r},{g},{b})"
    return "rgb(74,140,60)"


# How each crop reads on the page. A crop not listed (a grower's own
# records may have wheat, say) shows as written, on a plain tint.
_CROP_NAMES = {"corn": "Corn", "soybean": "Soybeans"}
_CROP_TINTED = ("corn", "soybean")


def crop_name(crop: str | None) -> str:
    """'corn' -> 'Corn', 'soybean' -> 'Soybeans', anything else as written."""
    crop = (crop or "").strip()
    return _CROP_NAMES.get(crop.lower(), crop[:1].upper() + crop[1:])


def _crop_class(crop: str | None) -> str:
    key = (crop or "").strip().lower()
    return f"pf-crop-{key}" if key in _CROP_TINTED else "pf-crop-other"


def _money(value: float) -> str:
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(value):,.0f}"


class _Projection:
    """lon/lat -> SVG pixels, east to the right, north up, with a degree of
    longitude shortened by cos(latitude) so fields keep their real shape."""

    def __init__(self, fields: list[dict]):
        self.min_lon = min(f["min_lon"] for f in fields)
        self.max_lon = max(f["max_lon"] for f in fields)
        self.min_lat = min(f["min_lat"] for f in fields)
        self.max_lat = max(f["max_lat"] for f in fields)
        self.kx = math.cos(math.radians((self.min_lat + self.max_lat) / 2))
        span_x = max((self.max_lon - self.min_lon) * self.kx, 1e-9)
        span_y = max(self.max_lat - self.min_lat, 1e-9)
        inner_w = MAP_WIDTH - 2 * _PAD
        self.scale = min(inner_w / span_x, (_MAX_HEIGHT - 2 * _PAD) / span_y)
        self.height = round(span_y * self.scale + 2 * _PAD)
        self.offset_x = _PAD + (inner_w - span_x * self.scale) / 2

    def box(self, f: dict) -> tuple[float, float, float, float]:
        x0 = self.offset_x + (f["min_lon"] - self.min_lon) * self.kx * self.scale
        x1 = self.offset_x + (f["max_lon"] - self.min_lon) * self.kx * self.scale
        y0 = _PAD + (self.max_lat - f["max_lat"]) * self.scale
        y1 = _PAD + (self.max_lat - f["min_lat"]) * self.scale
        return x0, y0, x1, y1


_SHORT = {"North": "N", "South": "S", "East": "E", "West": "W"}
_CHAR_W = 0.58  # average glyph width, as a fraction of the font size


def _fit(lines: list[str], w: float) -> float:
    return min(13.0, w * 0.92 / (_CHAR_W * max(len(s) for s in lines)))


def _label(
    name: str, acres: float, x0: float, y0: float, x1: float, y1: float, crop: str = ""
) -> str:
    """The field's name (and acres and crop, where there's room), sized to
    fit its box: one line, else two, else with North/South/East/West shortened."""
    w, h = x1 - x0, y1 - y0
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    words = name.split()
    tries = [[name]]
    if len(words) > 1:
        best = min(
            range(1, len(words)),
            key=lambda i: abs(len(" ".join(words[:i])) - len(name) / 2),
        )
        tries.append([" ".join(words[:best]), " ".join(words[best:])])
    tries.append([" ".join(_SHORT.get(word, word) for word in words)])
    # The first way that reads comfortably (9px or more), else the biggest.
    fitted = [(t, _fit(t, w)) for t in tries]
    lines, size = next(((t, f) for t, f in fitted if f >= 9.0), max(fitted, key=lambda tf: tf[1]))
    size = max(7.0, size)
    lh = size * 1.15
    small = size * 0.85
    show_acres = h > (len(lines) + 1) * lh + 6
    # The crop goes beside the acres when it fits, else on a line of its
    # own when there's room, else only in the box's colour and hover text.
    extra = [f"{acres:,.0f} ac"] if show_acres else []
    if show_acres and crop:
        both = f"{extra[0]} · {crop.lower()}"
        if _CHAR_W * small * len(both) <= w * 0.92:
            extra = [both]
        elif h > (len(lines) + 2) * lh + 6:
            extra.append(crop.lower())
    top = cy - ((len(lines) + len(extra)) * lh) / 2 + size * 0.85
    out = [
        f'<text x="{cx:.1f}" y="{top + i * lh:.1f}" class="pf-map-name" '
        f'font-size="{size:.1f}">{escape(line)}</text>'
        for i, line in enumerate(lines)
    ]
    out += [
        f'<text x="{cx:.1f}" y="{top + (len(lines) + i) * lh:.1f}" class="pf-map-acres" '
        f'font-size="{small:.1f}">{escape(text)}</text>'
        for i, text in enumerate(extra)
    ]
    return "".join(out)


def _yield_cells(grid: dict, x0: float, y0: float, x1: float, y1: float) -> str:
    rows, cols = grid["rows"], grid["cols"]
    cw, ch = (x1 - x0) / cols, (y1 - y0) / rows
    out = []
    for r, row in enumerate(grid["cells"]):
        for c, value in enumerate(row):
            x, y = x0 + c * cw, y0 + r * ch
            if value is None:
                out.append(
                    f'<rect x="{x:.1f}" y="{y:.1f}" width="{cw + 0.4:.1f}" height="{ch + 0.4:.1f}" '
                    'class="pf-map-nodata"><title>Too few yield readings here</title></rect>'
                )
            else:
                out.append(
                    f'<rect x="{x:.1f}" y="{y:.1f}" width="{cw + 0.4:.1f}" height="{ch + 0.4:.1f}" '
                    f'fill="{_yield_colour(value, grid["min"], grid["max"])}">'
                    f"<title>{value:.1f} bu/ac</title></rect>"
                )
    return "".join(out)


def map_svg(field_map: dict, context: FollowUpContext | None = None) -> str:
    fields = field_map["fields"]
    if not fields:
        return ""
    proj = _Projection(fields)
    selected = field_map.get("selected") or {}
    sel_name = selected.get("name")
    parts = [
        f'<svg class="pf-map-svg" viewBox="0 0 {MAP_WIDTH} {proj.height}" '
        'xmlns="http://www.w3.org/2000/svg" role="img" '
        f'aria-label="Map of the farm\'s fields in {field_map["season"]}">'
    ]
    sel_box = None
    for f in fields:
        x0, y0, x1, y1 = proj.box(f)
        is_sel = f["name"] == sel_name
        if is_sel:
            sel_box = (x0, y0, x1, y1)
        tip = f'{f["name"]}: {f["acres"]:,.0f} ac of {crop_name(f["crop"]).lower()} in {field_map["season"]}'
        parts.append(
            f'<g class="pf-map-field{" pf-map-selected" if is_sel else ""}" tabindex="0" '
            f'role="button" data-ask="{escape(field_question(f["name"], context))}">'
            f"<title>{escape(tip)}. Click to ask about it.</title>"
            f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" '
            f'class="pf-map-box {_crop_class(f["crop"])}"/>'
        )
        grid = selected.get("yield") if is_sel else None
        if grid and grid.get("min") is not None:
            parts.append(_yield_cells(grid, x0, y0, x1, y1))
        else:
            parts.append(_label(f["name"], f["acres"], x0, y0, x1, y1, f["crop"]))
        parts.append("</g>")
    if sel_box is not None:
        x0, y0, x1, y1 = sel_box
        parts.append(
            f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" '
            'class="pf-map-outline"/>'
        )
        tag = f'{sel_name} · {selected.get("acres", 0):,.0f} ac'
        if selected.get("crop"):
            tag += f' · {selected["crop"].lower()}'
        tw = 7.2 * len(tag) + 16
        tx = min(max((x0 + x1) / 2 - tw / 2, 2), MAP_WIDTH - tw - 2)
        ty = y0 - 24 if y0 > 26 else y1 + 4
        parts.append(
            f'<g class="pf-map-tag"><rect x="{tx:.1f}" y="{ty:.1f}" width="{tw:.1f}" height="20" '
            f'rx="5"/><text x="{tx + tw / 2:.1f}" y="{ty + 14:.1f}">{escape(tag)}</text></g>'
        )
    parts.append("</svg>")
    return "".join(parts)


def _crop_key(field_map: dict) -> str:
    """Which crops are in which fields this season: a swatch per crop,
    the same tint as on the map, with how many fields grew it."""
    counts: dict[str, int] = {}
    for f in field_map["fields"]:
        if f.get("crop"):
            counts[f["crop"]] = counts.get(f["crop"], 0) + 1
    if not counts:
        return ""
    items = "".join(
        f'<span class="pf-crop-item"><span class="pf-key {_crop_class(crop)}"></span>'
        f'{escape(crop_name(crop))} · {n} field{"s" if n != 1 else ""}</span>'
        for crop, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    )
    return (
        f'<p class="pf-map-crops"><span>Crops in {field_map["season"]}:</span>{items}</p>'
    )


def _legend(field_map: dict) -> str:
    return _crop_key(field_map) + _yield_legend(field_map)


def _yield_legend(field_map: dict) -> str:
    selected = field_map.get("selected")
    season = field_map["season"]
    if not selected:
        return (
            f'<p class="pf-map-note">{len(field_map["fields"])} fields in {season}, '
            "from your boundary file.</p>"
        )
    grid = selected.get("yield")
    crop = selected.get("crop", "")
    if not grid or grid.get("min") is None:
        return (
            f'<p class="pf-map-note">No yield monitor readings for {escape(selected["name"])} '
            f"in {season}, so the field is left plain.</p>"
        )
    notes = [f'{grid["point_count"]:,} combine readings, averaged']
    if grid["empty_cells"]:
        n = grid["empty_cells"]
        notes.append(f'{n} grey square{"s" if n != 1 else ""} had too few readings')
    if grid["points_outside"]:
        notes.append(f'{grid["points_outside"]} readings fell outside the field boundary')
    return (
        '<div class="pf-map-legend">'
        f"<span>{season} {escape(crop)} yield, bu/ac:</span>"
        f'<strong>{grid["min"]:.0f}</strong><span class="pf-map-ramp"></span>'
        f'<strong>{grid["max"]:.0f}</strong></div>'
        f'<p class="pf-map-note">{escape("; ".join(notes))}.</p>'
    )


def map_card_html(field_map: dict | None, context: FollowUpContext | None = None) -> str:
    """The map card: eyebrow, the map, its legend, and how to use it."""
    if not field_map or not field_map.get("fields"):
        return EMPTY_MAP_HTML
    return (
        '<div class="pf-map-card">'
        f'<p class="pf-eyebrow">Your farm · {field_map["season"]} boundary file</p>'
        f"{map_svg(field_map, context)}{_legend(field_map)}"
        '<p class="pf-map-hint">Click any field to ask about it. Drawn from your records, '
        "not by the AI.</p></div>"
    )


# Short enough to sit under the year in a season square.
_SHORT_CROP = {"soybean": "soy"}


def season_strip_html(
    field_map: dict | None, context: FollowUpContext | None = None
) -> str:
    """Profit per acre, season by season, for the field on the map: red for
    a loss, green for a profit. Empty when no field is selected."""
    selected = (field_map or {}).get("selected")
    if not selected or not selected.get("seasons"):
        return ""
    name = selected["name"]
    squares = []
    for s in selected["seasons"]:
        verdict = "lost" if s["lost_money"] else "made"
        crop = s.get("crop") or ""
        tip = (
            f'{s["season"]}{", " + crop.lower() if crop else ""}: {verdict} '
            f'{_money(abs(s["profit_per_acre"]))}/ac '
            f'({_money(s["profit"])} total). Click to look inside the field that year.'
        )
        crop_tag = f'<small>{escape(_SHORT_CROP.get(crop.lower(), crop.lower()))}</small>' if crop else ""
        current = " pf-season-current" if s["season"] == selected.get("season") else ""
        squares.append(
            f'<button type="button" class="pf-season pf-season-{"loss" if s["lost_money"] else "profit"}'
            f'{current}" data-ask="{escape(season_question(name, s["season"], context))}" '
            f'title="{escape(tip)}"><span>{s["season"]}</span>{crop_tag}</button>'
        )
    losses = sum(1 for s in selected["seasons"] if s["lost_money"])
    crop_line = ""
    if selected.get("crop"):
        crop_line = (
            f'<p class="pf-crop-line"><span class="pf-key {_crop_class(selected["crop"])}"></span>'
            f'<span>{escape(name)} grew <strong>{escape(crop_name(selected["crop"]).lower())}</strong> '
            f'in {selected.get("season")}</span></p>'
        )
    return (
        '<div class="pf-season-strip">'
        f"{crop_line}"
        f'<p class="pf-season-head">{escape(name)}, profit by season: lost money in '
        f'{losses} of {len(selected["seasons"])}</p>'
        f'<div class="pf-season-row">{"".join(squares)}</div>'
        '<p class="pf-season-key"><span class="pf-key pf-key-loss"></span>lost money '
        '<span class="pf-key pf-key-profit"></span>made money</p></div>'
    )


# Any element with data-ask (a field on the map, a year on the strip) asks
# its question: put it in the hidden box, then press the hidden button, the
# same chain an example button runs. Ignored while a question is being
# answered (the Ask button is disabled then).
MAP_CLICK_JS = """<script>
(() => {
  const ask = (el) => {
    const q = el.getAttribute('data-ask');
    const box = document.querySelector('#pf-map-pick textarea, #pf-map-pick input');
    const go = document.getElementById('pf-map-go');
    const busy = document.getElementById('pf-ask')?.disabled;
    if (!q || !box || !go || busy) return;
    box.value = q;
    box.dispatchEvent(new Event('input', { bubbles: true }));
    setTimeout(() => go.click(), 60);
  };
  document.addEventListener('click', (e) => {
    const el = e.target.closest && e.target.closest('[data-ask]');
    if (el) ask(el);
  });
  document.addEventListener('keydown', (e) => {
    if (e.key !== 'Enter' && e.key !== ' ') return;
    const el = e.target.closest && e.target.closest('.pf-map-field[data-ask]');
    if (el) { e.preventDefault(); ask(el); }
  });
})();
</script>"""
