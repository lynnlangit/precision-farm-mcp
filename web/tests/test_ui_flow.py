"""The question box and the "Ask" button, driven in a real browser.

What a grower can do with the box, and how many questions each action sends
(counted from the audit log, where every question is written once):

    typing, clicking away, pasting      -> nothing
    Enter                               -> the question, once
    Shift+Enter                         -> a new line, nothing sent
    "Ask"                               -> the question, once
    double click / Enter then click     -> once (controls lock while answering)
    empty or blank box                  -> nothing
    the same question again             -> asked again exactly as the first time
    New subject                         -> empties everything, drops an answer still on its way
    an example or "Ask next" button     -> fills the box and asks it, once
    switching farm                      -> asks the box's question of the other farm, once

By default the app runs with a stand-in for Gemma (tests/standin_gemma.py):
the servers, records and checks are real, only the two model calls are
scripted. On a Mac with Ollama, UI_REAL_GEMMA=1 runs the same tests against
gemma3:4b (slower; the content checks hold for it too).

    uv run --project web playwright install chromium     # once
    uv run --project web pytest -m ui web/tests -v
    UI_REAL_GEMMA=1 uv run --project web pytest -m ui web/tests -v

Needs both farms' records generated and ingested (see the FARMER_GUIDE); skipped
otherwise.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

pytestmark = pytest.mark.ui

playwright_api = pytest.importorskip("playwright.sync_api")

from farm_host.farms import FARMS  # noqa: E402
from farm_web.app import switch_label  # noqa: E402

HERE = Path(__file__).resolve().parent
REAL_GEMMA = os.environ.get("UI_REAL_GEMMA") == "1"
# How long one answer may take: the stand-in takes ~2 s; gemma3:4b on a
# laptop CPU can take much longer.
ANSWER_TIMEOUT_MS = 240_000 if REAL_GEMMA else 60_000
ASK_LABEL = "Ask"
BUSY_LABEL = "Looking it up..."

EAST_80 = "Was East 80 a bad field or just a bad year?"
MARGINAL = "Was the Marginal Eighty a bad field or just a bad year?"
SOUTH_160 = "Was South 160 South a bad field or just a bad year?"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _records_ready() -> bool:
    return all(f.data_dir.exists() and f.confirm_store.exists() for f in FARMS.values())


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    """The web app on a free port, with its own audit log."""
    if not _records_ready():
        pytest.skip("generate and ingest both farms first (README, 'Quick start')")
    audit = tmp_path_factory.mktemp("ui") / "audit.jsonl"
    port = _free_port()
    args = ["--no-browser", "--port", str(port), "--audit-log", str(audit)]
    cmd = (
        [sys.executable, "-m", "farm_web.app", *args]
        if REAL_GEMMA
        else [sys.executable, str(HERE / "standin_gemma.py"), *args]
    )
    env = {**os.environ, "STANDIN_DELAY": os.environ.get("STANDIN_DELAY", "1.0")}
    proc = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    url = f"http://127.0.0.1:{port}/"
    deadline = time.time() + 120
    while time.time() < deadline:
        if proc.poll() is not None:
            out = proc.stdout.read().decode(errors="replace") if proc.stdout else ""
            pytest.fail(f"farm-web exited early:\n{out[-3000:]}")
        try:
            urllib.request.urlopen(url, timeout=2)
            break
        except OSError:
            time.sleep(0.5)
    else:
        proc.kill()
        pytest.fail("farm-web didn't start within 120 s")
    yield url, audit
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


@pytest.fixture(scope="module")
def browser():
    with playwright_api.sync_playwright() as pw:
        exe = os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE")
        try:
            b = pw.chromium.launch(executable_path=exe) if exe else pw.chromium.launch()
        except Exception as e:  # noqa: BLE001
            pytest.skip(f"no Chromium for Playwright ({e}); run `uv run --project web "
                        "playwright install chromium`")
        yield b
        b.close()


class Box:
    """One browser tab on the app, plus the audit log to count questions."""

    def __init__(self, page, audit: Path):
        self.page = page
        self.audit = audit
        self.text = page.locator("#pf-question textarea")
        self.ask = page.locator("#pf-ask")
        # "New subject", under the small map on the answer card; it
        # presses the hidden Clear button (#pf-clear).
        self.clear = page.locator("#pf-answer .pf-newsub")
        self.answer = page.locator("#pf-answer")
        self.proof = page.locator("#pf-answer .pf-proof-btn")
        self.checks = page.locator("#pf-checks")
        self._seen = len(self._queries())

    def _queries(self) -> list[dict]:
        if not self.audit.exists():
            return []
        rows = [json.loads(line) for line in self.audit.read_text().splitlines() if line.strip()]
        return [r for r in rows if r.get("event") == "query"]

    def sent(self) -> list[dict]:
        """The questions sent since the last call (one audit 'query' row each)."""
        rows = self._queries()
        new, self._seen = rows[self._seen:], len(rows)
        return new

    def idle(self) -> None:
        """Wait until no question is being answered."""
        playwright_api.expect(self.ask).to_have_text(ASK_LABEL, timeout=ANSWER_TIMEOUT_MS)
        playwright_api.expect(self.ask).to_be_enabled(timeout=ANSWER_TIMEOUT_MS)
        self.page.wait_for_timeout(300)  # let the last outputs render

    def settle(self, ms: int = 1500) -> None:
        """Give a stray event the chance to fire, then wait for quiet."""
        self.page.wait_for_timeout(ms)
        self.idle()

    def type(self, question: str) -> None:
        self.text.click()
        self.text.fill("")
        self.text.press_sequentially(question, delay=5)

    def example(self, group: str, question: str) -> None:
        types = self.page.locator(".pf-example-types").first
        group_row = types.get_by_text(group).first
        if not group_row.is_visible():
            types.get_by_text("Example questions", exact=False).first.click()
        accordion = self.page.locator(".pf-example-group", has_text=group).first
        button = accordion.get_by_role("button", name=question, exact=True)
        if not button.is_visible():
            accordion.get_by_text(group).first.click()
        button.click()


@pytest.fixture
def box(app, browser):
    url, audit = app
    # A new tab: its own follow-up context. Reduced motion keeps the answer
    # card still ("watch it get checked" doesn't play), so these tests read
    # the finished card; test_checking_plays_only_when_asked_then_settles plays it.
    page = browser.new_page(reduced_motion="reduce")
    page.goto(url)
    page.locator("#pf-question textarea").wait_for()
    b = Box(page, audit)
    yield b
    page.close()


# --- What sends a question, and how many times --------------------------------


def test_typing_and_clicking_away_sends_nothing(box):
    box.type(EAST_80)
    box.page.locator("body").click(position={"x": 5, "y": 5})  # blur
    box.text.click()
    box.page.wait_for_timeout(2500)
    assert box.sent() == []
    playwright_api.expect(box.answer).to_contain_text("Click a field on the map")


def test_enter_sends_the_question_once(box):
    box.type(MARGINAL)
    box.text.press("Enter")
    box.settle()
    sent = box.sent()
    assert [r["question"] for r in sent] == [MARGINAL]
    assert box.text.input_value() == MARGINAL  # Enter sent it; it didn't add a line
    playwright_api.expect(box.answer).to_contain_text("bad field")


def test_shift_enter_adds_a_line_and_sends_nothing(box):
    box.type("Was East 80")
    box.text.press("Shift+Enter")
    box.page.wait_for_timeout(2000)
    assert box.sent() == []
    assert box.text.input_value() == "Was East 80\n"


def test_button_sends_once_and_locks_while_answering(box):
    box.type(MARGINAL)
    box.ask.click()
    # While it's being answered the button says so and nothing can ask again.
    playwright_api.expect(box.ask).to_have_text(BUSY_LABEL)
    playwright_api.expect(box.ask).to_be_disabled()
    playwright_api.expect(box.text).to_be_disabled()
    box.idle()
    assert [r["question"] for r in box.sent()] == [MARGINAL]
    playwright_api.expect(box.text).to_be_enabled()


def test_double_click_sends_once(box):
    box.type(MARGINAL)
    box.ask.dblclick()
    box.settle(3000)
    assert len(box.sent()) == 1


def test_enter_then_click_sends_once(box):
    box.type(MARGINAL)
    box.text.press("Enter")
    box.ask.click(force=True, timeout=2000)  # lands on the locked button
    box.settle(3000)
    assert len(box.sent()) == 1
    # The refused second press shows no error, just the one answer.
    playwright_api.expect(box.page.locator(".toast-body")).to_have_count(0)
    playwright_api.expect(box.answer).to_contain_text("bad field")


@pytest.mark.parametrize("text", ["", "   "])
def test_empty_or_blank_box_sends_nothing(box, text):
    box.text.fill(text)
    box.ask.click()
    box.settle()
    box.text.press("Enter")
    box.settle()
    assert box.sent() == []
    playwright_api.expect(box.answer).to_contain_text("Click a field on the map")


def test_asking_the_same_question_again_repeats_it_exactly(box):
    """The second press used to go to the parser as a follow-up to its own
    answer -- a different prompt, so it could come back different."""
    box.type(SOUTH_160)
    box.ask.click()
    box.idle()
    first_answer = box.answer.inner_text()
    box.ask.click()
    box.idle()
    sent = box.sent()
    assert [r["question"] for r in sent] == [SOUTH_160, SOUTH_160]
    assert all("follow_up_context" not in r for r in sent)
    assert box.answer.inner_text() == first_answer


def test_a_new_question_after_an_answer_is_a_follow_up(box):
    box.type(SOUTH_160)
    box.ask.click()
    box.idle()
    box.type("How dry was 2018?")
    box.ask.click()
    box.idle()
    second = box.sent()[-1]
    assert second["question"] == "How dry was 2018?"
    assert second["follow_up_context"]["field_name"] == "South 160 South"


def test_clear_empties_everything(box):
    box.type(SOUTH_160)
    box.ask.click()
    box.idle()
    box.clear.click()
    box.page.wait_for_timeout(500)
    assert box.text.input_value() == ""
    playwright_api.expect(box.answer).to_contain_text("Click a field on the map")
    # ...and the next question starts over: no follow-up context.
    box.sent()
    box.type("How dry was 2018?")
    box.ask.click()
    box.idle()
    assert "follow_up_context" not in box.sent()[-1]


def test_clear_drops_an_answer_still_on_its_way(box):
    box.type(MARGINAL)  # a first answer, so there is a subject to drop
    box.ask.click()
    box.idle()
    box.type(SOUTH_160)
    box.ask.click()
    playwright_api.expect(box.ask).to_have_text(BUSY_LABEL)
    box.clear.click()
    playwright_api.expect(box.ask).to_have_text(ASK_LABEL)  # unlocked at once
    box.page.wait_for_timeout(6000 if not REAL_GEMMA else 30000)  # the lookup finishes...
    assert box.text.input_value() == ""
    playwright_api.expect(box.answer).to_contain_text("Click a field on the map")
    playwright_api.expect(box.answer).not_to_contain_text("Talking about:")  # ...and is dropped


def test_example_button_fills_the_box_and_asks_once(box):
    box.example("Bad field or bad year?", MARGINAL)
    box.settle()
    assert [r["question"] for r in box.sent()] == [MARGINAL]
    assert box.text.input_value() == MARGINAL
    # Pressing the button afterwards asks it again, the same way.
    box.ask.click()
    box.idle()
    sent = box.sent()
    assert len(sent) == 1 and "follow_up_context" not in sent[0]


def test_examples_lock_while_answering(box):
    box.example("Bad field or bad year?", SOUTH_160)
    other = box.page.locator(".pf-example-group", has_text="Bad field or bad year?").get_by_role(
        "button", name=MARGINAL, exact=True
    )
    playwright_api.expect(other).to_be_disabled()
    box.settle()
    assert [r["question"] for r in box.sent()] == [SOUTH_160]
    assert box.text.input_value() == SOUTH_160  # the box shows what was answered


def test_ask_next_button_asks_once_as_a_follow_up(box):
    box.type(SOUTH_160)
    box.ask.click()
    box.idle()
    box.sent()
    follow = box.page.locator(".pf-followups-group button:visible").first
    label = follow.inner_text().strip()
    follow.click()
    box.settle()
    sent = box.sent()
    assert [r["question"] for r in sent] == [label]
    assert sent[0]["follow_up_context"]["field_name"] == "South 160 South"
    assert box.text.input_value() == label


def test_switching_farm_asks_the_question_again_once(box):
    box.type(MARGINAL)
    box.ask.click()
    box.idle()
    box.sent()
    box.page.get_by_text(switch_label(FARMS["farm1b"]), exact=True).click()
    playwright_api.expect(box.answer.locator('[data-farm="farm1b"]')).to_have_count(
        1, timeout=ANSWER_TIMEOUT_MS
    )
    box.settle()
    sent = box.sent()
    assert [r["question"] for r in sent] == [MARGINAL]
    assert "follow_up_context" not in sent[0]  # the other farm's answer isn't context


def test_switching_farm_with_an_empty_box_sends_nothing(box):
    box.page.get_by_text(switch_label(FARMS["farm1b"]), exact=True).click()
    box.settle(3000)
    assert box.sent() == []


# --- What comes back: positive and negative eval questions --------------------

POSITIVE = [
    (MARGINAL, "bad field"),
    ("Which fields made money in 2019 and 2020?", "Depot Forty"),
    ("How dry was 2018?", "172.6"),
]

NEGATIVE = [
    # Out of scope: a prediction, not a look back at the records.
    "What will corn prices be next spring?",
    "Should I plant soybeans on East 80 next year?",
    # In scope, but no such field in the records.
    "Was Imaginary Quarter a bad field or just a bad year?",
]


@pytest.mark.parametrize("question,expected", POSITIVE)
def test_positive_questions_are_answered(box, question, expected):
    box.type(question)
    box.ask.click()
    box.idle()
    assert len(box.sent()) == 1
    playwright_api.expect(box.answer).to_contain_text(expected)
    playwright_api.expect(box.answer.locator(".pf-answer-refused")).to_have_count(0)


@pytest.mark.parametrize("question", NEGATIVE)
def test_negative_questions_are_refused(box, question):
    box.type(question)
    box.text.press("Enter")
    box.idle()
    assert len(box.sent()) == 1
    playwright_api.expect(box.answer.locator(".pf-answer-refused")).to_have_count(1)
    playwright_api.expect(box.answer).to_contain_text("I don't know")


def test_a_refusal_after_an_answer_keeps_the_page_usable(box):
    box.type(MARGINAL)
    box.ask.click()
    box.idle()
    box.type(NEGATIVE[0])
    box.ask.click()
    box.idle()
    playwright_api.expect(box.answer.locator(".pf-answer-refused")).to_have_count(1)
    box.type(MARGINAL)
    box.ask.click()
    box.idle()
    playwright_api.expect(box.answer).to_contain_text("bad field")
    assert len(box.sent()) == 3


def test_east_80_shows_the_ai_sentence_withheld(box):
    """Eval 2: the model blames the weather, which no record shows."""
    box.example("Bad field or bad year?", EAST_80)
    box.settle()
    assert [r["question"] for r in box.sent()] == [EAST_80]
    playwright_api.expect(box.answer).to_contain_text("We stopped the AI\u2019s own sentence.")
    playwright_api.expect(box.answer).to_contain_text("bad year")
    playwright_api.expect(box.checks).to_contain_text("1 of 9 failed")
    playwright_api.expect(box.checks).to_contain_text("other checks passed")
    # The same question typed and sent with the button gives the same result.
    box.type(EAST_80)
    box.ask.click()
    box.idle()
    playwright_api.expect(box.answer).to_contain_text("We stopped the AI\u2019s own sentence.")
    assert len(box.sent()) == 1


# --- The farm map ---------------------------------------------------------------

MAP_FIELD = "Was Marginal Eighty a bad field or just a bad year?"
MAP_SEASON = "Is any part of Marginal Eighty losing money in 2024?"


def test_the_whole_farm_is_on_the_map_before_any_question(box):
    fields = box.page.locator("#pf-map .pf-map-field")
    playwright_api.expect(fields.first).to_be_visible(timeout=ANSWER_TIMEOUT_MS)
    assert fields.count() == 11  # every field in the latest boundary file
    assert box.page.locator("#pf-map .pf-map-selected").count() == 0
    assert box.sent() == []  # drawing the map asks nothing


def test_clicking_a_field_asks_about_it_once(box):
    field = box.page.locator('#pf-map .pf-map-field[data-ask*="Marginal Eighty"]')
    field.wait_for(timeout=ANSWER_TIMEOUT_MS)
    field.click()
    box.settle()
    assert [r["question"] for r in box.sent()] == [MAP_FIELD]
    assert box.text.input_value() == MAP_FIELD  # the box shows what was asked
    playwright_api.expect(box.page.locator("#pf-map .pf-map-selected")).to_have_count(1)
    playwright_api.expect(box.answer.locator(".pf-pic-bar")).to_have_count(10)
    playwright_api.expect(box.answer).to_contain_text("Field: Marginal Eighty")


def test_clicking_a_year_asks_about_that_season_once(box):
    box.page.locator('#pf-map .pf-map-field[data-ask*="Marginal Eighty"]').click()
    box.settle()
    box.sent()
    box.answer.locator('.pf-pic-bar[data-season="2024"]').click()
    box.settle()
    assert [r["question"] for r in box.sent()] == [MAP_SEASON]
    playwright_api.expect(box.answer.locator(".pf-headline")).to_contain_text("lost money")


# --- "Watch it get checked" -------------------------------------------------


@pytest.fixture
def moving_box(app, browser):
    url, audit = app
    page = browser.new_page(reduced_motion="no-preference")
    page.goto(url)
    page.locator("#pf-question textarea").wait_for()
    b = Box(page, audit)
    yield b
    page.close()


def test_checking_plays_only_when_asked_then_settles(moving_box):
    """An answer arrives finished and still. "Watch it being checked", in the
    proof, points its numbers to where they came from, checks the AI's
    sentence and pulls it out, and the card ends as it began. A click skips."""
    box = moving_box
    playing = box.page.locator("#pf-answer .pf-answer.pf-playing")
    stopped = box.answer.locator(".pf-ai-stopped")
    box.type(EAST_80)
    box.ask.click()
    box.idle()
    box.page.wait_for_timeout(1500)
    playwright_api.expect(playing).to_have_count(0)  # never by itself
    box.proof.click()
    watch = box.answer.get_by_text("Watch it being checked")
    watch.click()
    playing.wait_for()
    box.page.locator("#pf-wires path.pf-wire").first.wait_for(state="attached")
    playwright_api.expect(stopped).to_be_hidden()
    playwright_api.expect(playing).to_have_count(0, timeout=15_000)
    playwright_api.expect(stopped).to_be_visible()
    playwright_api.expect(box.answer.locator(".pf-anim-ai")).to_be_hidden()
    assert box.page.locator("#pf-wires path.pf-wire").count() == 0

    watch.click()
    playing.wait_for()
    box.page.locator("body").click(position={"x": 5, "y": 5})
    playwright_api.expect(playing).to_have_count(0)
    playwright_api.expect(stopped).to_be_visible()
    assert len(box.sent()) == 1  # playing and skipping ask nothing


# --- The quiet answer, its proof, and "More" --------------------------------


def test_the_proof_opens_in_the_pictures_place_and_closes(box):
    box.type(EAST_80)
    box.ask.click()
    box.idle()
    picture, cards = box.answer.locator(".pf-picture"), box.answer.locator(".pf-proof-card")
    playwright_api.expect(box.answer.locator(".pf-headline")).to_have_text("Bad year, not a bad field")
    playwright_api.expect(picture).to_be_visible()
    playwright_api.expect(cards.first).to_be_hidden()
    playwright_api.expect(box.checks).to_be_hidden()
    box.proof.click()
    playwright_api.expect(picture).to_be_hidden()
    assert cards.count() == 4
    playwright_api.expect(cards.last).to_be_visible()
    playwright_api.expect(box.checks).to_be_visible()
    # "Show the records" opens the list inside the numbers panel.
    box.answer.get_by_text("Show the records").click()
    playwright_api.expect(box.page.locator("#pf-numbers .pf-records").first).to_be_visible()
    box.proof.click()
    playwright_api.expect(picture).to_be_visible()
    playwright_api.expect(box.checks).to_be_hidden()
    assert len(box.sent()) == 1  # looking at the proof asks nothing


def test_see_what_it_wrote_goes_straight_to_the_blocked_sentence(box):
    box.type(EAST_80)
    box.ask.click()
    box.idle()
    warning = box.answer.locator(".pf-line-withheld")
    playwright_api.expect(warning).to_be_visible()
    playwright_api.expect(box.answer).not_to_contain_text("weather pattern")
    warning.get_by_text("See what it wrote").click()
    playwright_api.expect(box.checks.locator(".pf-struck").first).to_be_visible()


def test_more_shows_the_other_suggestions_and_the_examples(box):
    box.type(EAST_80)
    box.ask.click()
    box.idle()
    nexts, more = box.page.locator("button.pf-next"), box.page.locator("#pf-more")
    examples = box.page.locator(".pf-example-types").first
    playwright_api.expect(nexts.nth(0)).to_be_visible()
    playwright_api.expect(nexts.nth(1)).to_be_hidden()
    playwright_api.expect(examples).to_be_hidden()
    more.click()
    playwright_api.expect(nexts.nth(1)).to_be_visible()
    playwright_api.expect(examples).to_be_visible()
    # The next answer folds it again.
    nexts.nth(1).click()
    box.settle()
    assert len(box.sent()) == 2
    playwright_api.expect(nexts.nth(1)).to_be_hidden()


def test_the_map_is_big_before_an_answer_and_after_new_subject(box):
    svg = box.page.locator("#pf-map .pf-map-svg")
    svg.wait_for(timeout=ANSWER_TIMEOUT_MS)
    big = svg.bounding_box()["width"]
    box.type(EAST_80)
    box.ask.click()
    box.idle()
    assert svg.bounding_box()["width"] < big / 2
    box.clear.click()
    box.page.wait_for_timeout(500)
    assert abs(svg.bounding_box()["width"] - big) < 2
    playwright_api.expect(box.page.locator(".pf-example-types").first).to_be_visible()


# --- "Same question, two ways" ----------------------------------------------


def test_gemma_alone_comparison_opens_and_closes(box):
    """The link under an answer asks Gemma the question with no records and
    shows its answer, checked, beside the one from the records, in place of
    the map; "Back to the answer" brings the answer back. It isn't a new question."""
    box.type(EAST_80)
    box.ask.click()
    box.idle()
    box.proof.click()
    box.answer.get_by_text("See both side by side").click()
    page = box.page.locator("#pf-compare.pf-cmp-show .pf-compare")
    page.wait_for(timeout=ANSWER_TIMEOUT_MS)
    playwright_api.expect(page).to_contain_text("Gemma alone")
    playwright_api.expect(page).to_contain_text("Gemma + your records")
    playwright_api.expect(box.page.locator("#pf-map")).to_be_hidden()
    box.idle()
    page.get_by_text("Back to the answer").click()
    playwright_api.expect(box.page.locator("#pf-map")).to_be_visible()
    playwright_api.expect(page).to_be_hidden()
    assert len(box.sent()) == 1
    events = [json.loads(line)["event"] for line in box.audit.read_text().splitlines()]
    assert events[-1] == "unaided_answer"
    # Showing it again asks Gemma nothing new.
    box.answer.get_by_text("See both side by side").click()
    page.wait_for()
    events_after = [json.loads(line)["event"] for line in box.audit.read_text().splitlines()]
    assert events_after.count("unaided_answer") == events.count("unaided_answer")


# --- The season story ----------------------------------------------------------


def test_season_story_opens_and_closes(box):
    """The answer card's season story link shows the field's seasons in one
    picture in place of the map; Back brings the map back. Nothing is asked."""
    box.type(EAST_80)
    box.ask.click()
    box.idle()
    bar = box.page.locator(".pf-topbar")
    width = bar.bounding_box()["width"]
    box.proof.click()
    box.answer.get_by_text("See East 80\u2019s season story").click()
    page = box.page.locator("#pf-story.pf-story-show .pf-story")
    page.wait_for(timeout=ANSWER_TIMEOUT_MS)
    # The page keeps its width: it once shrank to the chart's and squeezed
    # the question box, cutting a question off.
    assert abs(bar.bounding_box()["width"] - width) < 2
    playwright_api.expect(page).to_contain_text("East 80: 10 seasons in one picture")
    playwright_api.expect(page).to_contain_text("2020: worst year")
    playwright_api.expect(box.page.locator("#pf-map")).to_be_hidden()
    page.get_by_text("Back to the answer").click()
    playwright_api.expect(box.page.locator("#pf-map")).to_be_visible()
    playwright_api.expect(page).to_be_hidden()
    assert len(box.sent()) == 1
    # It opens again from the same answer.
    box.answer.get_by_text("See East 80\u2019s season story").click()
    page.wait_for()
    box.page.locator("#pf-story .pf-story-back").click()


# --- The other questions' pictures ---------------------------------------------


def test_clicking_a_field_in_the_ranking_asks_about_it(box):
    box.type("Which fields made money in the last five years?")
    box.ask.click()
    box.idle()
    box.sent()
    row = box.answer.locator('.pf-pic-row[data-ask*="Marginal Eighty"]')
    # The bars are really drawn: the widest is much longer than it is tall.
    bar = box.answer.locator(".pf-pic-row .pf-pic-mark").first.bounding_box()
    assert bar["width"] > 5 * bar["height"]
    row.click()
    box.settle()
    assert [r["question"] for r in box.sent()] == [MAP_FIELD]


# --- The question stays readable -------------------------------------------------


def test_the_whole_question_shows_beside_its_answer(box):
    """The longest questions the app itself suggests fit in the box, and the
    foot of the answer still fits a 1280x720 projector."""
    fits = "e => e.scrollWidth <= e.clientWidth && e.scrollHeight <= e.clientHeight + 2"
    box.page.set_viewport_size({"width": 1280, "height": 720})
    box.type("Do the yield monitor and scale tickets agree on Elevator Forty-Depot Forty in 2024?")
    assert box.text.evaluate(fits)
    assert box.text.bounding_box()["height"] < 60  # on one line
    # Longer than the line: the box grows, and Ask stays inside the bar.
    box.type("Was the Marginal Eighty a bad field or just a bad year? " * 3)
    assert box.text.evaluate(fits)
    bar = box.page.locator(".pf-topbar").bounding_box()
    ask = box.ask.bounding_box()
    assert ask["y"] + ask["height"] <= bar["y"] + bar["height"]
    box.type(MAP_FIELD)
    box.ask.click()
    box.settle()
    door = box.page.locator(".pf-proof-btn").bounding_box()
    assert door["y"] + door["height"] <= 720
