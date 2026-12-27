"""The season story: one field's seasons side by side in one picture, on a
page over the map (like "Same question, two ways").

One column per season. Rows: the crop, profit per acre (green above $0,
red below), yield (a dot sized against this field's usual yield for that
crop), the farm's rain, nitrogen from the as-applied log, and, only for a
field the weeding robot worked, the robot's passes and herbicide.

Everything is drawn by code from field_map's selected field (see
farm_core.season_story), so it needs no extra lookup and the AI never sees
it. The notes under the chart are written by fixed rules here: the worst
season, the driest season, the best seasons, the robot season. They state
what the records show side by side and never name a cause.
"""

from __future__ import annotations

import statistics
from html import escape

# Chart geometry (SVG user units; the SVG scales to the page width).
WIDTH = 1200
LEFT = 170  # label column
RIGHT = 20
TOP = 36  # season labels sit above this

INK = "#2e2219"
INK_SOFT = "#6a5a48"
EDGE = "#cfbc93"
PROFIT = "#2f6b3a"
LOSS = "#9c3b2b"
RAIN = "#7f9bcf"
RAIN_INK = "#2f5d8a"
NITROGEN = "#6b5a4a"
HIGHLIGHT = "#fbefd6"
HIGHLIGHT_INK = "#8a5a12"
CROP_FILL = {"corn": "#f0dc96", "soybean": "#d3e0b4", "wheat": "#e4caa2", "canola": "#f5ea78"}
CROP_DOT = {"corn": "#d9a441", "soybean": "#5e7d3a", "wheat": "#a9824c", "canola": "#b8a400"}
CROP_WORD = {"corn": "Corn", "soybean": "Soy", "wheat": "Wheat", "canola": "Canola"}
CROP_PLURAL = {"corn": "corn", "soybean": "soybeans", "wheat": "spring wheat", "canola": "canola"}

# Rain within this share of the farm's average season counts as normal.
NORMAL_RAIN = 0.15


def _yy(season: int) -> str:
    return f"\u2019{season % 100:02d}"


def _money(value: float) -> str:
    sign = "\u2212" if value < 0 else ""
    return f"{sign}${abs(value):,.0f}"


def _num(value: float) -> str:
    return f"{value:,.1f}".rstrip("0").rstrip(".") if value % 1 else f"{value:,.0f}"


def _crop_summary(seasons: list[dict]) -> str:
    crops = [s.get("crop") or "" for s in seasons]
    kinds = sorted(set(crops))
    if len(kinds) == 1:
        return f"{CROP_PLURAL.get(kinds[0], kinds[0])} every season"
    if set(kinds) == {"corn", "soybean"} and all(a != b for a, b in zip(crops, crops[1:])):
        return "corn and soybeans in rotation"
    if set(kinds) == {"wheat", "canola", "soybean"} and all(
        a != b for a, b in zip(crops, crops[1:])
    ):
        return "spring wheat, canola and soybeans in rotation"
    return " and ".join(CROP_PLURAL.get(k, k) for k in kinds)


def _usual_yield(seasons: list[dict]) -> dict[str, float]:
    """This field's middle yield for each crop: what a dot is sized against."""
    by_crop: dict[str, list[float]] = {}
    for s in seasons:
        if s.get("yield_bu_ac") is not None:
            by_crop.setdefault(s.get("crop") or "", []).append(s["yield_bu_ac"])
    return {crop: statistics.median(v) for crop, v in by_crop.items() if v}


# -- the notes ----------------------------------------------------------------


def story_notes(seasons: list[dict]) -> list[dict]:
    """Up to four notes, each {"season" or None, "kind", "title", "text"}, by
    fixed rules: the worst season (when one lost money), the driest season
    (when it isn't the worst), the best one or two seasons, and the weeding
    robot's season. Facts from the rows only; never a cause."""
    if not seasons:
        return []
    notes: list[dict] = []
    rains = [s["rain_in"] for s in seasons if s.get("rain_in") is not None]
    avg_rain = sum(rains) / len(rains) if rains else None

    def rain_phrase(s: dict) -> str:
        r = s.get("rain_in")
        if r is None or not avg_rain:
            return ""
        if abs(r - avg_rain) <= NORMAL_RAIN * avg_rain:
            return "with normal rain"
        word = "less" if r < avg_rain else "more"
        return f"with {word} rain than usual ({_num(r)} in)"

    worst = min(seasons, key=lambda s: (s["profit_per_acre"], s["season"]))
    if worst["profit_per_acre"] < 0:
        crop = CROP_PLURAL.get(worst.get("crop") or "", worst.get("crop") or "")
        bits = []
        if worst.get("yield_bu_ac") is not None:
            bits.append(f"{_num(worst['yield_bu_ac'])} bu/ac of {crop}")
        rp = rain_phrase(worst)
        if rp:
            bits.append(rp)
        text = " ".join(bits)
        notes.append(
            {
                "season": worst["season"],
                "kind": "worst",
                "title": f"{worst['season']}: worst year, {_money(worst['profit_per_acre'])}/ac",
                "text": (text[:1].upper() + text[1:] + ". " if text else "")
                + "Records don\u2019t say why.",
            }
        )
    else:
        notes.append(
            {
                "season": None,
                "kind": "best",
                "title": "Made money every season",
                "text": f"Lowest: {worst['season']}, {_money(worst['profit_per_acre'])}/ac.",
            }
        )

    with_rain = [s for s in seasons if s.get("rain_in") is not None]
    if with_rain:
        driest = min(with_rain, key=lambda s: (s["rain_in"], s["season"]))
        if driest["season"] != worst["season"] or worst["profit_per_acre"] >= 0:
            p = driest["profit_per_acre"]
            outcome = f"and a loss of {_money(abs(p))}/ac" if p < 0 else f"and made {_money(p)}/ac"
            notes.append(
                {
                    "season": driest["season"],
                    "kind": "driest",
                    "title": f"{driest['season']}: driest season",
                    "text": f"{_num(driest['rain_in'])} in of rain on the farm, {outcome}.",
                }
            )

    made = [s for s in seasons if s["profit_per_acre"] > 0]
    if len(seasons) > 1 and made:
        best = sorted(made, key=lambda s: (-s["profit_per_acre"], s["season"]))[:2]
        best.sort(key=lambda s: s["season"])
        crops = [CROP_PLURAL.get(s.get("crop") or "", s.get("crop") or "") for s in best]
        if len(best) == 2:
            title = f"Best years: {best[0]['season']} and {best[1]['season']}"
            text = f"Both {crops[0]}" if crops[0] == crops[1] else f"{crops[0].capitalize()}, then {crops[1]}"
            text += f": {_money(best[0]['profit_per_acre'])} and {_money(best[1]['profit_per_acre'])}/ac."
        else:
            title = f"Best year: {best[0]['season']}"
            text = f"{crops[0].capitalize()}: {_money(best[0]['profit_per_acre'])}/ac."
        notes.append({"season": best[-1]["season"], "seasons": [s["season"] for s in best],
                      "kind": "best", "title": title, "text": text})

    for s in seasons:
        robot = s.get("robot")
        if robot:
            passes = robot["passes"]
            notes.append(
                {
                    "season": s["season"],
                    "kind": "robot",
                    "title": f"{s['season']}: weeding robot",
                    "text": f"{robot['robot']}, {passes} pass{'es' if passes != 1 else ''}, "
                    f"{robot['herbicide_qt_ac']:.2f} qt/ac of herbicide on the whole field.",
                }
            )
    return notes


# -- the chart ----------------------------------------------------------------


def _text(x, y, s, size=13, fill=INK, anchor="middle", weight=None, italic=False) -> str:
    w = f' font-weight="{weight}"' if weight else ""
    i = ' font-style="italic"' if italic else ""
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-size="{size}" '
        f'fill="{fill}"{w}{i}>{escape(s)}</text>'
    )


def _row_label(y: float, title: str, sub: str) -> str:
    return _text(16, y, title, 14, INK, "start", 700) + _text(16, y + 17, sub, 12, INK_SOFT, "start")


def chart_svg(selected: dict, highlight: int | None = None, notes: list[dict] | None = None) -> str:
    seasons = selected["seasons"]
    n = len(seasons)
    col = (WIDTH - LEFT - RIGHT) / n
    cx = {s["season"]: LEFT + col * (i + 0.5) for i, s in enumerate(seasons)}
    badge = {}
    for i, note in enumerate(notes or []):
        for season in note.get("seasons") or ([note["season"]] if note.get("season") else []):
            badge.setdefault(season, []).append(i + 1)

    # Row positions, top to bottom.
    y_crop = TOP + 18
    profit_top = y_crop + 44
    profit_h = 200
    y_yield = profit_top + profit_h + 52
    y_rain = y_yield + 70
    rain_h = 70
    y_n = y_rain + rain_h + 34
    y_robot = y_n + 60
    has_robot = bool(selected.get("has_robot"))
    height = (y_robot + 40) if has_robot else (y_n + 44)

    out = [
        f'<svg class="pf-story-chart" viewBox="0 0 {WIDTH} {height:.0f}" role="img" '
        'xmlns="http://www.w3.org/2000/svg" font-family="system-ui,-apple-system,Segoe UI,sans-serif" '
        f'aria-label="{escape(selected["name"])}, season by season">'
    ]
    if highlight in cx:
        x = cx[highlight] - col / 2 + 4
        out.append(
            f'<rect class="pf-story-hl" x="{x:.1f}" y="{TOP - 26}" width="{col - 8:.1f}" '
            f'height="{height - TOP + 22:.0f}" rx="10" fill="{HIGHLIGHT}" opacity=".75"/>'
        )
    for s in seasons:
        x = cx[s["season"]]
        out.append(_text(x, TOP - 6, _yy(s["season"]), 15, INK, weight=700))
        if highlight == s["season"]:
            out.append(_text(x, height - 6, "your answer", 12, HIGHLIGHT_INK, weight=700))
        for j, number in enumerate(badge.get(s["season"], [])):
            bx = x + col / 2 - 16 - j * 20
            out.append(
                f'<circle cx="{bx:.1f}" cy="{TOP - 11}" r="9" fill="{INK}"/>'
                + _text(bx, TOP - 7, str(number), 11, "#fff", weight=700)
            )

    # Crop
    out.append(_row_label(y_crop + 4, "Crop", "from boundary files"))
    for s in seasons:
        crop = s.get("crop") or ""
        x = cx[s["season"]]
        w = min(76, col - 16)
        out.append(
            f'<rect x="{x - w / 2:.1f}" y="{y_crop - 13}" width="{w:.1f}" height="26" rx="13" '
            f'fill="{CROP_FILL.get(crop, "#eee")}" stroke="{EDGE}"/>'
            + _text(x, y_crop + 5, CROP_WORD.get(crop, crop.capitalize()), 13)
        )

    # Profit per acre: bars from a $0 line, scaled to the biggest season.
    out.append(_row_label(profit_top + 16, "Profit per acre", "ledger + scale tickets"))
    biggest = max((abs(s["profit_per_acre"]) for s in seasons), default=0) or 1
    lows = min(0.0, min(s["profit_per_acre"] for s in seasons))
    highs = max(0.0, max(s["profit_per_acre"] for s in seasons))
    span = (highs - lows) or biggest
    zero = profit_top + 18 + (profit_h - 36) * highs / span
    scale = (profit_h - 36) / span
    out.append(
        f'<line x1="{LEFT - 10}" x2="{WIDTH - RIGHT}" y1="{zero:.1f}" y2="{zero:.1f}" stroke="{EDGE}"/>'
        + _text(LEFT - 16, zero + 4, "$0", 11, INK_SOFT, "end")
    )
    bar_w = min(44, col * 0.5)
    for s in seasons:
        x, p = cx[s["season"]], s["profit_per_acre"]
        h = max(1.5, abs(p) * scale)
        color = LOSS if p < 0 else PROFIT
        y = zero - h if p >= 0 else zero
        out.append(
            f'<rect class="pf-story-bar" x="{x - bar_w / 2:.1f}" y="{y:.1f}" width="{bar_w:.1f}" '
            f'height="{h:.1f}" rx="4" fill="{color}"><title>{s["season"]}: '
            f'{escape(_money(p))}/ac</title></rect>'
        )
        ty = y - 6 if p >= 0 else zero + h + 15
        out.append(_text(x, ty, _money(p), 12, color, weight=600))

    # Yield: a dot per season, sized against this field's usual for that crop.
    out.append(_row_label(y_yield - 6, "Yield", "bu/ac, scale tickets"))
    out.append(_text(16, y_yield + 28, "bigger dot = more than this", 11, INK_SOFT, "start"))
    out.append(_text(16, y_yield + 42, "field\u2019s usual for that crop", 11, INK_SOFT, "start"))
    usual = _usual_yield(seasons)
    max_r = min(28, col / 2 - 6)
    for s in seasons:
        bu = s.get("yield_bu_ac")
        x = cx[s["season"]]
        if bu is None:
            out.append(_text(x, y_yield + 4, "\u2014", 12, INK_SOFT))
            continue
        base = usual.get(s.get("crop") or "") or bu or 1
        r = max(4.0, min(max_r, 0.75 * max_r * (bu / base) ** 0.5)) if base else 4.0
        out.append(
            f'<circle cx="{x:.1f}" cy="{y_yield:.1f}" r="{r:.1f}" '
            f'fill="{CROP_DOT.get(s.get("crop") or "", "#999")}" opacity=".85">'
            f'<title>{s["season"]}: {escape(_num(bu))} bu/ac</title></circle>'
            + _text(x, y_yield + max_r + 16, _num(bu), 12)
        )

    # Rain: the farm's own weather record, one total per season.
    out.append(_row_label(y_rain + 10, "Rain", "inches, farm weather"))
    rains = [s.get("rain_in") for s in seasons if s.get("rain_in") is not None]
    most = max(rains, default=0) or 1
    for s in seasons:
        r = s.get("rain_in")
        if r is None:
            continue
        x = cx[s["season"]]
        h = max(2.0, rain_h * r / most)
        y = y_rain + rain_h - h + 12
        out.append(
            f'<rect x="{x - 16:.1f}" y="{y:.1f}" width="32" height="{h:.1f}" rx="3" fill="{RAIN}"/>'
            + _text(x, y - 5, _num(r), 11, RAIN_INK)
        )

    # Nitrogen from the as-applied log, which starts partway through.
    out.append(_row_label(y_n, "Nitrogen", "lb N/ac, as-applied log"))
    ns = [s["nitrogen_lb_n_ac"] for s in seasons if s.get("nitrogen_lb_n_ac") is not None]
    most_n = max(ns, default=0) or 1
    before = [s["season"] for s in seasons if not s.get("nitrogen_logged")]
    if before:
        x0 = cx[before[0]] - col / 2
        x1 = cx[before[-1]] + col / 2
        start = selected.get("nitrogen_logs_start")
        msg = f"not logged before {start}" if start else "not logged"
        out.append(_text((x0 + x1) / 2, y_n + 4, msg, 12, "#a8977f", italic=True))
    for s in seasons:
        if not s.get("nitrogen_logged"):
            continue
        x = cx[s["season"]]
        v = s.get("nitrogen_lb_n_ac")
        if v is None:
            out.append(_text(x, y_n + 4, "none", 11, INK_SOFT))
            continue
        w = max(2.0, (col - 20) * v / most_n)
        out.append(
            f'<rect x="{x - w / 2:.1f}" y="{y_n - 8}" width="{w:.1f}" height="16" rx="3" fill="{NITROGEN}"/>'
            + _text(x, y_n + 24, _num(v), 11, NITROGEN)
        )

    # The weeding robot, only on a field it worked.
    if has_robot:
        out.append(_row_label(y_robot - 4, "Weeding robot", "herbicide, robot\u2019s log"))
        for s in seasons:
            robot = s.get("robot")
            if not robot:
                continue
            x = cx[s["season"]]
            out.append(
                f'<rect x="{x - col / 2 + 8:.1f}" y="{y_robot - 18}" width="{col - 16:.1f}" height="36" '
                f'rx="8" fill="#e6eef7" stroke="{RAIN_INK}"/>'
                + _text(x, y_robot - 3, f"{robot['passes']} passes", 11, RAIN_INK, weight=700)
                + _text(x, y_robot + 11, f"{robot['herbicide_qt_ac']:.2f} qt/ac", 11, RAIN_INK)
            )

    out.append("</svg>")
    return "".join(out)


# -- the page -----------------------------------------------------------------


def story_available(field_map: dict | None) -> bool:
    selected = (field_map or {}).get("selected") or {}
    seasons = selected.get("seasons") or []
    return len(seasons) >= 2 and all("rain_in" in s for s in seasons)


def story_link_html(field_map: dict | None) -> str:
    """The answer card's link to the page, or "" when the answer has no
    field with seasons to show."""
    if not story_available(field_map):
        return ""
    name = field_map["selected"]["name"]
    return (
        '<button type="button" class="pf-story-link" title="Every season of this field '
        'in one picture: profit, yield, rain and nitrogen">'
        f"&#128202; See {escape(name)}\u2019s season story</button>"
    )


def story_html(field_map: dict | None, highlight: int | None = None, farm_name: str = "",
               key: str = "") -> str:
    """The whole page: heading, the chart, the numbered notes, and Back.
    `key` tells one answer's story from the next, so a new answer starts
    with the story closed."""
    if not story_available(field_map):
        return ""
    selected = field_map["selected"]
    seasons = selected["seasons"]
    notes = story_notes(seasons)
    acres = selected.get("acres")
    facts = [farm_name] if farm_name else []
    if acres:
        facts.append(f"{acres:,.0f} acres")
    facts.append(_crop_summary(seasons))
    first, last = seasons[0]["season"], seasons[-1]["season"]
    note_items = "".join(
        f'<li class="pf-story-note pf-story-note-{escape(n["kind"])}">'
        f'<span class="pf-story-num">{i}</span><div><strong>{escape(n["title"])}</strong>'
        f'<p>{escape(n["text"])}</p></div></li>'
        for i, n in enumerate(notes, start=1)
    )
    return (
        f'<div class="pf-story" data-key="{escape(key)}">'
        '<div class="pf-cmp-top"><div>'
        f'<h2 class="pf-cmp-title">{escape(selected["name"])}: {len(seasons)} seasons in one picture</h2>'
        f'<p class="pf-cmp-sub">{escape(" · ".join(facts))}, {first} to {last}. '
        "Every mark is drawn from your records by code, not by the AI.</p></div>"
        '<button type="button" class="pf-story-back">&#10005; Back to the answer</button></div>'
        f'<div class="pf-story-frame">{chart_svg(selected, highlight, notes)}</div>'
        f'<ol class="pf-story-notes">{note_items}</ol>'
        '<p class="pf-story-foot">Rain is the farm\u2019s weather record, the same for every field. '
        "The notes are written by code from the rows above; they say what happened, not why.</p>"
        "</div>"
    )


# Shows the story page in place of the map and the answer while the grower
# has it open; "Back to the answer" hides it. A new answer brings a new key,
# so its story starts closed. Only classes change here, never text, so the
# observer can't feed itself.
STORY_JS = """<script>
(function () {
  if (window.pfStory) return;
  window.pfStory = true;
  let open = null;
  function sync() {
    const box = document.getElementById('pf-story');
    if (!box) return;
    const page = box.querySelector('.pf-story');
    const on = !!page && open !== null && page.dataset.key === open;
    if (on && !box.classList.contains('pf-story-show')) window.scrollTo(0, 0);
    box.classList.toggle('pf-story-show', on);
    document.querySelectorAll('.pf-main-row, .pf-example-types').forEach(
      (el) => el.classList.toggle('pf-story-hide', on));
  }
  new MutationObserver(sync).observe(document.documentElement, { childList: true, subtree: true });
  document.addEventListener('click', (e) => {
    const t = e.target.closest ? e.target : null;
    if (!t) return;
    if (t.closest('.pf-story-link')) {
      const page = document.querySelector('#pf-story .pf-story');
      open = page ? page.dataset.key : null;
      sync();
    } else if (t.closest('.pf-story-back')) {
      open = null;
      sync();
    }
  });
})();
</script>"""
