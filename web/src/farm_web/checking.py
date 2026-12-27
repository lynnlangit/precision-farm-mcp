"""The pieces of the answer card that "watch it get checked" animates
(static/checking.js): numbers in a sentence that point to where they came
from, the "From your records" chips, the nine check dots and the stamps.

The HTML here is the card's finished state. The script only hides and then
reveals it step by step, so with the script off (or reduced motion on) a
grower sees the same answer, just without the show.

Every string from the records or the model goes through html.escape.
"""

from __future__ import annotations

import re
from html import escape
from importlib.resources import files

# Numbers worth pointing at: money, percentages, plain counts and years.
_NUMBER = r"\$?-?\d[\d,]*(?:\.\d+)?(?:%|/ac\b)?"
# A count that is followed, within two words, by "season(s)" points to the
# whole picture ("10 recorded seasons", "3 of its 10 seasons").
_SEASON_COUNT = re.compile(r"^(?:\s+[\w'-]+){0,4}?\s+seasons?\b")
_YEAR = re.compile(r"^(?:19|20)\d\d$")


def _target(token: str, after: str, field_names: set[str], seasons: set[int]) -> str:
    if token in field_names:
        return f"field:{token}"
    if _YEAR.match(token) and int(token) in seasons:
        return f"season:{token}"
    if _SEASON_COUNT.match(after) and token.isdigit():
        return "seasons"
    if token.startswith("$"):
        return "money"
    return "records"


def traced_html(text: str, field_map: dict | None) -> str:
    """`text`, escaped, with each field name and number wrapped in a span
    that says where it came from: the field on the map, a year on the season
    strip, the whole strip, the money records (ledger, scale tickets) or all
    the records chips."""
    fields = (field_map or {}).get("fields") or []
    field_names = {f["name"] for f in fields if f.get("name")}
    selected = (field_map or {}).get("selected") or {}
    seasons = {s["season"] for s in selected.get("seasons") or () if "season" in s}
    names = sorted(field_names, key=len, reverse=True)
    pattern = "|".join([*(re.escape(n) for n in names), _NUMBER])
    out: list[str] = []
    pos = 0
    for m in re.finditer(rf"(?<![\w.]){pattern}", text):
        token = m.group(0)
        if not any(ch.isdigit() for ch in token) and token not in field_names:
            continue
        out.append(escape(text[pos:m.start()]))
        to = _target(token, text[m.end():], field_names, seasons)
        out.append(f'<span class="pf-trace" data-to="{escape(to)}">{escape(token)}</span>')
        pos = m.end()
    out.append(escape(text[pos:]))
    return "".join(out)


def record_chips_html(records: list[dict] | None) -> str:
    """ "From your records:" and one chip per kind of record the lookup
    read (Cost ledger, Scale tickets, ...), in the order they were read."""
    kinds: dict[str, list[dict]] = {}
    for r in records or ():
        kinds.setdefault(r.get("kind") or r.get("label") or "", []).append(r)
    chips = []
    for kind, rows in kinds.items():
        label = rows[0].get("label") or kind.replace("_", " ").capitalize()
        tip = "; ".join(
            f'{r.get("path", "")}{" (" + r["tab"] + ")" if r.get("tab") else ""}: '
            f'{r.get("count_text", "")}'
            for r in rows
        )
        chips.append(
            f'<span class="pf-chip-rec" data-kind="{escape(kind)}" title="{escape(tip)}">'
            f"{escape(label)}</span>"
        )
    if not chips:
        return ""
    return '<p class="pf-from"><span>From your records:</span>' + "".join(chips) + "</p>"


def check_dots_html(checks: tuple[tuple[str, str], ...], failed: tuple[str, ...] = ()) -> str:
    """The nine checks as dots, in the order they run: a tick for a pass, a
    cross for a fail. The label of each is its tooltip."""
    dots = []
    for name, label in checks:
        bad = name in failed
        dots.append(
            f'<span class="pf-dot {"no" if bad else "ok"}" title="{escape(label)}" '
            f'data-label="{escape(label)}">{"&#10007;" if bad else "&#10003;"}</span>'
        )
    return '<span class="pf-dots" aria-hidden="true">' + "".join(dots) + "</span>"


def stamp_html(text: str, tone: str = "ok") -> str:
    return f'<span class="pf-stamp pf-stamp-{escape(tone)}">&#10003; {escape(text)}</span>'


REPLAY_HTML = (
    '<button type="button" class="pf-replay" title="Play the checking this answer went through">'
    "&#9654; Watch it being checked</button>"
)

# The script that plays it, for the page head. "</" can't appear inside a
# script element, so the file never writes it.
CHECKING_JS = (
    "<script>" + (files("farm_web") / "static" / "checking.js").read_text(encoding="utf-8") + "</script>"
)
