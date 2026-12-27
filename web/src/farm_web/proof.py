"""What's behind "Show me the proof": four numbered cards that take the
picture's place, in the order a teacher would ask about them -- which records,
what numbers, what the AI added, and what it says with no records at all --
and under them the field's yield squares and its season story.

The cards point to the panels and pages that already hold the detail ("How we
checked it", "The numbers behind it", the season story, "Same question, two
ways"); nothing is said twice in two wordings. static/proof.js opens and
closes them, and the same file runs in the web demo.
"""

from __future__ import annotations

from importlib.resources import files

SHOW_LABEL = "Show me the proof"
HIDE_LABEL = "Hide the proof"

# Opens the proof, and the panel named in data-open, and brings it into view.
SEE_WHAT_IT_WROTE = (
    '<button type="button" class="pf-open" data-open="checks">See what it wrote</button>'
)


def door_html(stamp: str) -> str:
    """The one line at the foot of the answer: the promise, and the button
    that backs it up."""
    return (
        f'<div class="pf-door">{stamp}'
        '<button type="button" class="pf-proof-btn" aria-expanded="false">'
        f'<span class="pf-when-shut">{SHOW_LABEL} &#9662;</span>'
        f'<span class="pf-when-open">{HIDE_LABEL} &#9652;</span></button></div>'
    )


def _card(number: int, name: str, title: str, body: str, link: str) -> str:
    return (
        f'<section class="pf-proof-card pf-proof-{name}"><span class="pf-proof-n">{number}</span>'
        f"<h3>{title}</h3>{body}{link}</section>"
    )


def proof_html(
    *, subject: str, records: str, numbers: str, ai: str, watch: str, compare: str,
    heading: str, yield_box: str, story_link: str,
) -> str:
    """Every argument is finished HTML, already escaped by its maker."""
    cards = (
        _card(1, "records", "Which records did it use?", records,
              '<button type="button" class="pf-open" data-open="records">Show the records</button>')
        + _card(2, "numbers", "What are the numbers?", numbers,
                '<button type="button" class="pf-open" data-open="numbers">See all the numbers</button>')
        + _card(3, "ai", "What did the AI add?", ai, watch)
        + _card(4, "alone", "What if it had no records?",
                "<p>Ask Gemma the same question without your records, and compare the two "
                "answers.</p>", compare)
    )
    field = (
        f'<div class="pf-proof-field">{heading}{yield_box}{story_link}</div>'
        if heading or yield_box or story_link
        else ""
    )
    return f'<div class="pf-proof">{subject}<div class="pf-proof-cards">{cards}</div>{field}</div>'


PROOF_JS = (
    "<script>" + (files("farm_web") / "static" / "proof.js").read_text(encoding="utf-8") + "</script>"
)
