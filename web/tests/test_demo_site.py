"""The built demo site (demo/site, published to GitHub Pages): every
example question has a recorded answer on both farms, so does every map
button (each field, each year in the picture), every file the page
loads is there, and nothing names a path on the computer it was made on.
No model, servers or browser: it only reads files."""

from __future__ import annotations

import html
import json
import re

import pytest

from farm_host.examples import EXAMPLES
from farm_host.farms import FARMS, REPO_ROOT

SITE = REPO_ROOT / "demo" / "site"
INDEX = SITE / "answers" / "index.json"

pytestmark = pytest.mark.skipif(not INDEX.exists(), reason="no demo site built")


def manifest() -> dict:
    return json.loads(INDEX.read_text())


def test_every_example_is_recorded_on_both_farms():
    answers = manifest()["answers"]
    for farm in FARMS:
        for _, questions in EXAMPLES:
            for q in questions:
                assert q in answers[farm], f"{farm}: no recorded answer to {q!r}"


def _normalize(q: str) -> str:
    """As demo.js looks questions up."""
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", q.lower())).strip()


def test_every_map_button_has_an_answer():
    m = manifest()
    for farm, answers in m["answers"].items():
        have = {_normalize(q) for q in answers}
        pages = {"the farm map": m["empty_maps"][farm]}
        for question, name in answers.items():
            record = json.loads((SITE / "answers" / farm / name).read_text())
            pages[question] = record["map"] + record["answer"]
        dead = sorted(
            {(html.unescape(q), where) for where, page in pages.items()
             for q in re.findall(r'data-ask="([^"]*)"', page)
             if _normalize(html.unescape(q)) not in have}
        )
        assert not dead, f"{farm}: {len(dead)} map buttons with no answer, e.g. {dead[:3]}"


def test_every_listed_answer_file_exists_and_matches():
    for farm, answers in manifest()["answers"].items():
        for question, name in answers.items():
            record = json.loads((SITE / "answers" / farm / name).read_text())
            assert record["farm"] == farm and record["question"] == question
            for key in ("answer", "checks", "numbers", "map"):
                assert isinstance(record[key], str)


def test_examples_have_their_two_extra_pages():
    # Every answer with a season story link has the story to show; every
    # example answer offering "Same question, two ways" has it recorded.
    examples = {q for _, qs in EXAMPLES for q in qs}
    compared = 0
    for farm, answers in manifest()["answers"].items():
        for question, name in answers.items():
            record = json.loads((SITE / "answers" / farm / name).read_text())
            if "pf-story-link" in record["answer"]:
                assert 'class="pf-story"' in record["story"], f"{farm}: no story for {question!r}"
            if question in examples and "pf-compare-link" in record["answer"]:
                assert 'class="pf-compare"' in record["compare"], f"{farm}: no comparison for {question!r}"
                compared += 1
    assert compared, "no example answer has a recorded comparison"


def test_both_farms_have_a_map_before_the_first_question():
    maps = manifest()["empty_maps"]
    for farm in FARMS:
        assert "pf-map-svg" in maps[farm]


def test_the_page_loads_only_its_own_files():
    page = (SITE / "index.html").read_text()
    refs = re.findall(r'(?:href|src)="([^"]+)"', page)
    local = [r for r in refs if not r.startswith(("https://", "#", "mailto:"))]
    assert "demo.js" in local and "demo.css" in local
    for ref in local:
        assert (SITE / ref).exists(), f"index.html loads {ref}, which isn't in demo/site"
    assert "<script type=\"module\"" not in page  # none of Gradio's own scripts


def test_no_local_paths_anywhere():
    home = re.compile(r"/(Users|home)/[^/\s\"<]+/")
    for path in SITE.rglob("*"):
        if path.is_file() and path.suffix in (".html", ".json", ".js", ".css"):
            text = path.read_text()
            assert str(REPO_ROOT) not in text, path
            assert not home.search(text), f"{path.relative_to(SITE)} names a home folder"


def test_published_script_and_styles_are_current():
    # build.py copies demo.js and demo.css; the published copies must be current.
    here = REPO_ROOT / "scripts" / "demo_site"
    for name in ("demo.js", "demo.css"):
        assert (SITE / name).read_text() == (here / name).read_text(), (
            f"demo/site/{name} is out of date: run scripts/demo_site/build.py"
        )


def test_a_question_about_one_season_is_recorded_for_the_others():
    """Few pictures have years to click, so these are asked by the crawl
    itself (record.other_seasons)."""
    for farm, answers in manifest()["answers"].items():
        for season in range(2022, 2026):
            for q in (f"What did I put on N 80 in {season}?",
                      f"Does the seed cost on Sheyenne Bottom in {season} look right?"):
                assert q in answers, f"{farm}: no recorded answer to {q!r}"
