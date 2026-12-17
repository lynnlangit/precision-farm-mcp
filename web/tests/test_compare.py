"""'Same question, two ways' (farm_web.compare): Gemma alone beside the
answer from the records."""

from __future__ import annotations

from farm_model.unaided import UnaidedOutcome
from farm_web.compare import compare_html
from farm_web.view import CHECKS, build_view
from test_view import _outcome, _result

GUESS = "East 80 had a bad 2021: yields fell to 140 bu/ac and it lost $120/ac to drought."
FAILED = UnaidedOutcome(
    text=GUESS, reachable=True, failed_checks=("ungrounded", "unsupported_cause"),
    ungrounded_numbers=(120.0, 140.0, 2021.0),
)


def test_numbers_the_records_lack_are_marked_and_listed():
    html = compare_html("Was East 80 a bad field?", _result(), FAILED, CHECKS)
    for n in ("2021", "140", "$120"):
        assert f'<span class="pf-bad">{n}</span>' in html
    assert "2021, 140 and $120 aren" in html
    assert "Failed 2 of 9 checks" in html
    assert html.count('class="pf-dot no"') == 2
    assert "What to notice" in html and "numbers that aren" in html
    # the right-hand side is the answer from the records
    assert "had a bad year, not a bad field." in html
    assert "Every number comes from your records" in html
    assert "Back to the map" in html


def test_passing_and_unreachable_say_so():
    ok = UnaidedOutcome(text="I don't have your records.", reachable=True)
    html = compare_html("q", _result(), ok, CHECKS)
    assert "Passed all 9 checks" in html and "it had nothing to go on" in html
    down = UnaidedOutcome(text="", reachable=False)
    html = compare_html("q", _result(), down, CHECKS)
    assert "isn't running" in html and "What to notice" not in html


def test_model_text_is_escaped():
    bad = UnaidedOutcome(text="<img src=x onerror=alert(1)> 7", reachable=True,
                         failed_checks=("ungrounded",), ungrounded_numbers=(7.0,))
    html = compare_html("<b>q</b>", _result(), bad, CHECKS)
    assert "<img" not in html and "<b>q" not in html


def test_answer_card_offers_the_comparison():
    html = build_view(_result(narration=_outcome(context="It lost money in 2020."))).answer_html
    assert "What would Gemma say without your records?" in html
