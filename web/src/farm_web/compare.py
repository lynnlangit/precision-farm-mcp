"""'Same question, two ways': Gemma on its own beside the answer from the
grower's records, both on one page over the map.

Gemma alone sees only the question (farm_model.unaided). What it writes runs
through the same nine checks, against the records the real answer used, so
its numbers that no record has are marked red. The right-hand side is the
answer the grower already has, rebuilt from the same pieces as the answer
card. Every string from the model or the records is escaped.
"""

from __future__ import annotations

import re
from html import escape

from farm_host.cli import AnswerResult
from farm_model.unaided import UnaidedOutcome

from .checking import check_dots_html, record_chips_html, stamp_html, traced_html
from .icons import icon_svg

COMPARE_LINK_HTML = (
    '<button type="button" class="pf-compare-link" title="Ask Gemma the same question '
    'with none of your records, and put its answer beside this one">'
    "&#8644; What would Gemma say without your records?</button>"
)

_NUMBER = re.compile(r"\$?-?\d[\d,]*(?:\.\d+)?%?")


def _value(token: str) -> float | None:
    cleaned = token.replace("$", "").replace(",", "").replace("%", "")
    try:
        return float(cleaned)
    except ValueError:
        return None


def _marked(text: str, bad: set[float]) -> str:
    """`text`, escaped, with each number the records don't have marked red."""
    out, pos = [], 0
    for m in _NUMBER.finditer(text):
        if _value(m.group(0)) not in bad:
            continue
        out.append(escape(text[pos:m.start()]))
        out.append(f'<span class="pf-bad">{escape(m.group(0))}</span>')
        pos = m.end()
    out.append(escape(text[pos:]))
    return "".join(out)


def _number_list(text: str, bad: set[float]) -> str:
    """The unbacked numbers as Gemma wrote them, in order: "2021, 140 and 180"."""
    seen: list[str] = []
    for m in _NUMBER.finditer(text):
        if _value(m.group(0)) in bad and m.group(0) not in seen:
            seen.append(m.group(0))
    if len(seen) <= 1:
        return "".join(seen)
    return ", ".join(seen[:-1]) + " and " + seen[-1]


def _alone_card(unaided: UnaidedOutcome, checks: tuple[tuple[str, str], ...]) -> str:
    head = (
        '<div class="pf-cmp-who">'
        f'{icon_svg("ai-checked")}Gemma alone <span class="pf-cmp-badge pf-cmp-badge-alone">'
        "no records</span></div>"
        '<p class="pf-cmp-saw">It saw only the question.</p>'
    )
    if not unaided.reachable:
        return (
            f'<div class="pf-cmp-card pf-cmp-alone">{head}'
            "<p>The local AI model isn't running, so Gemma couldn't be asked.</p></div>"
        )
    if not unaided.text:
        return (
            f'<div class="pf-cmp-card pf-cmp-alone">{head}'
            "<p>Gemma didn't write anything this time.</p></div>"
        )
    bad = set(unaided.ungrounded_numbers)
    failed = unaided.failed_checks
    labels = dict(checks)
    n_failed = len([name for name, _ in checks if name in failed]) or len(failed)
    reasons = []
    for name in failed:
        label = labels.get(name, name)
        if name == "ungrounded" and bad:
            nums = _number_list(unaided.text, bad)
            label = f"{label}: {nums} {'aren' if ' and ' in nums else 'isn'}\u2019t" if nums else label
        reasons.append(f'<li><span class="pf-mark">&#10007;</span>{escape(label)}</li>')
    verdict = (
        f'<span class="pf-why">&#10007; Failed {n_failed} of {len(checks)} checks</span>'
        if failed
        else stamp_html(f"Passed all {len(checks)} checks")
    )
    return (
        f'<div class="pf-cmp-card pf-cmp-alone">{head}'
        f'<p class="pf-cmp-text">{_marked(unaided.text, bad)}</p>'
        f'<p class="pf-dots-row">{check_dots_html(checks, failed)}{verdict}</p>'
        + (f'<ul class="pf-cmp-reasons">{"".join(reasons)}</ul>' if reasons else "")
        + "</div>"
    )


def _records_card(result: AnswerResult, checks: tuple[tuple[str, str], ...]) -> str:
    n = result.narration
    fm = result.field_map
    parts = [
        '<div class="pf-cmp-card pf-cmp-records">',
        f'<div class="pf-cmp-who">{icon_svg("calculator")}Gemma + your records '
        '<span class="pf-cmp-badge pf-cmp-badge-records">checked</span></div>',
        '<p class="pf-cmp-saw">It saw the numbers your records gave, and code checked '
        "what it wrote.</p>",
        f'<p class="pf-cmp-lead">{traced_html(n.lead, fm) if n else escape(result.text)}</p>',
    ]
    if n and n.context:
        parts.append(
            f'<p class="pf-cmp-ai">{escape(n.context)} '
            f'{stamp_html(f"Passed all {len(checks)} checks")}</p>'
        )
    elif n and n.rejected_texts:
        parts.append(
            '<p class="pf-cmp-ai pf-cmp-ai-withheld">Gemma\u2019s extra sentence was withheld '
            "here: it failed a check too, and the checks caught it.</p>"
        )
    parts.append(stamp_html("Every number comes from your records", "ver"))
    parts.append(record_chips_html(result.records))
    parts.append("</div>")
    return "".join(parts)


def _lesson(unaided: UnaidedOutcome, checks: tuple[tuple[str, str], ...]) -> str:
    if not unaided.reachable or not unaided.text:
        return ""
    if unaided.failed_checks:
        made_up = (
            ": it used numbers that aren\u2019t in your records"
            if "ungrounded" in unaided.failed_checks
            else ""
        )
        text = (
            f"Gemma alone failed {len(unaided.failed_checks)} of the {len(checks)} checks your "
            f"answer has to pass{made_up}. It sounds just as sure of itself. The difference "
            "is your records, and the checks."
        )
    else:
        text = (
            "This time Gemma alone got through the checks, but it had nothing to go on: "
            "it hasn\u2019t seen your fields. Your answer\u2019s numbers all come from your "
            "own files."
        )
    return f'<p class="pf-cmp-lesson"><strong>What to notice:</strong> {escape(text)}</p>'


def compare_html(
    question: str,
    result: AnswerResult,
    unaided: UnaidedOutcome,
    checks: tuple[tuple[str, str], ...],
) -> str:
    """The whole comparison page: heading, the two answers side by side,
    and what to notice."""
    return (
        '<div class="pf-compare">'
        '<div class="pf-cmp-top"><div>'
        '<h2 class="pf-cmp-title">Same question, two ways</h2>'
        f'<p class="pf-cmp-q">\u201c{escape(question)}\u201d</p>'
        '<p class="pf-cmp-sub">Left: Gemma on its own, the way a chatbot answers. Right: '
        "Gemma with your records, checked. Same model, same question.</p></div>"
        '<button type="button" class="pf-compare-back">&#10005; Back to the map</button></div>'
        '<div class="pf-cmp-cols">'
        f"{_alone_card(unaided, checks)}{_records_card(result, checks)}</div>"
        f"{_lesson(unaided, checks)}</div>"
    )


# Shows the comparison page while #pf-compare holds one, in place of the
# map and the answer; "Back to the map" hides it again. The "What would Gemma say"
# link in the answer card presses the app's hidden button.
COMPARE_JS = """<script>
(function () {
  if (window.pfCompare) return;
  window.pfCompare = true;
  // Classes go on the pieces themselves, not on <body>: Gradio scopes the
  // app's stylesheet to its own container, so a body selector never matches.
  function sync() {
    const box = document.getElementById('pf-compare');
    if (!box) return;
    const on = !!box.querySelector('.pf-compare') && !document.body.dataset.pfBack;
    if (on && !box.classList.contains('pf-cmp-show')) window.scrollTo(0, 0);
    box.classList.toggle('pf-cmp-show', on);
    document.querySelectorAll('.pf-main-row, .pf-example-types').forEach(
      (el) => el.classList.toggle('pf-cmp-hide', on));
  }
  new MutationObserver(() => {
    if (!document.querySelector('#pf-compare .pf-compare')) delete document.body.dataset.pfBack;
    sync();
  }).observe(document.documentElement, { childList: true, subtree: true });
  function resetLink() {
    // Only a link still saying "Asking...": changing its text is itself a
    // change the observers below see, so an unconditional reset would loop.
    document.querySelectorAll('.pf-compare-link[data-label]').forEach((l) => {
      l.disabled = false;
      l.textContent = l.dataset.label;
      delete l.dataset.label;
    });
  }
  new MutationObserver(() => {
    if (document.querySelector('#pf-compare .pf-compare')) resetLink();
  }).observe(document.documentElement, { childList: true, subtree: true });
  document.addEventListener('click', (e) => {
    const t = e.target.closest ? e.target : null;
    if (!t) return;
    const link = t.closest('.pf-compare-link');
    if (link) {
      delete document.body.dataset.pfBack;
      // A comparison on the page always belongs to this answer (a new
      // question clears it), so showing it again asks Gemma nothing.
      if (document.querySelector('#pf-compare .pf-compare')) { sync(); return; }
      link.dataset.label = link.textContent;
      link.textContent = 'Asking Gemma without your records\\u2026';
      link.disabled = true;
      document.getElementById('pf-compare-go')?.click();
    } else if (t.closest('.pf-compare-back')) {
      document.body.dataset.pfBack = '1';
      sync();
      resetLink();
    }
  });
})();
</script>"""
