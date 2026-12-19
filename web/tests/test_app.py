"""The app builds and binds safely by default (no model, no servers)."""

import farm_web.app as web_app
from farm_host import preflight_cli
from farm_host.cli import AnswerResult
from farm_model.query_schema import QueryIntent, QueryObject
from farm_host.farms import FARMS
from farm_web.app import EXAMPLES, FarmPools, build_app, make_ask, parse_args


def test_app_builds(tmp_path):
    app = build_app(tmp_path / "audit.jsonl")
    assert app.title == "Precision Farm"


def test_localhost_only_by_default():
    assert parse_args([]).lan is False
    assert parse_args(["--lan"]).lan is True


def test_examples_are_the_eval_questions():
    assert sum(len(qs) for _, qs in EXAMPLES) == 15  # eval 10 is a refusal, left out
    from pathlib import Path

    doc = (Path(__file__).resolve().parents[2] / "docs" / "EVAL_QUESTIONS.md").read_text()
    for _, qs in EXAMPLES:
        for q in qs:
            assert f"**Q:** {q}" in doc, q


def _fake_answer(seen: list):
    async def fake(question, audit_log, env_overrides=None, context=None, fleet=None, **labels):
        seen.append(context)
        if question == "nonsense":
            return AnswerResult(text="no", ok=False, refusal_kind="out_of_scope")
        return AnswerResult(
            text="East 80 had a bad year.",
            ok=True,
            query=QueryObject(intent=QueryIntent.BAD_FIELD_OR_BAD_YEAR, field_name="east 80"),
            tool_args={"field_name": "east 80"},
            payload={"verdict": "bad_year", "field_name": "East 80",
                     "evidence": {"outlier_seasons": [2020]}},
        )
    return fake


class _FakePool:
    """Stands in for ServerPool: no servers, the coroutine just runs."""

    def __init__(self, farm=None):
        self.farm = farm

    def run(self, fn):
        import asyncio

        return asyncio.run(fn(None))


def _fake_pools(tmp_path, made=None):
    def factory(farm):
        if made is not None:
            made.append(farm.key)
        return _FakePool(farm)

    return FarmPools(tmp_path / "audit.jsonl", factory=factory)


def test_ask_carries_context_and_offers_follow_ups(monkeypatch, tmp_path):
    seen: list = []
    monkeypatch.setattr(web_app, "answer_question", _fake_answer(seen))
    ask = make_ask(tmp_path / "audit.jsonl", _fake_pools(tmp_path))

    out = ask("Was east 80 a bad field or just a bad year?", None)
    answer_html, _, _, _, state, heading, *buttons, map_html = out
    assert seen == [None]  # a first question has no context
    assert state == {"field_name": "East 80", "season": None, "intent": "bad_field_or_bad_year"}
    # What a follow-up builds on is shown once, in the answer card's
    # "Talking about:" line, with the "New subject" button beside it.
    assert "Talking about:" in answer_html and "East 80" in answer_html
    assert "pf-newsub" in answer_html
    assert heading["visible"] is False  # the "Ask next" chips need no heading
    assert buttons[0]["value"] == "Why was East 80 a bad year?"
    assert all(b["visible"] for b in buttons)

    # The next question gets that context; a refusal keeps it and hides suggestions.
    out = ask("nonsense", state)
    assert seen[-1].field_name == "East 80"
    assert out[4] == state
    # The refusal card still says what's remembered, so it can be dropped.
    assert "Talking about:</span> East 80" in out[0] and "pf-newsub" in out[0]
    assert out[5]["visible"] is False and not any(b["visible"] for b in out[6:-1])


def _check(name, ok):
    from farm_host.preflight_cli import CheckResult

    return CheckResult(name=name, ok=ok, detail="d", fix=None if ok else "do the thing")


def test_ready_check_collapses_when_all_pass_and_opens_on_a_problem(monkeypatch):
    monkeypatch.setattr(web_app, "check_ollama_running", lambda: (_check("Ollama", True), []))
    monkeypatch.setattr(web_app, "check_model_pulled", lambda pulled: _check("gemma", True))
    monkeypatch.setattr(preflight_cli, "check_synthetic_data", lambda d: _check("data", True))
    monkeypatch.setattr(preflight_cli, "check_confirmed_mappings", lambda d: _check("ingest", True))
    html = web_app.status_html()
    assert html.startswith('<details class="pf-status-wrap">')  # collapsed
    # Ollama, the model, and data + mappings for each of the three farms
    assert "Prerequisites loaded" in html and "8 of 8" in html
    assert web_app.status_panels() == ("", html)  # at the bottom

    monkeypatch.setattr(web_app, "check_model_pulled", lambda pulled: _check("gemma", False))
    html = web_app.status_html()
    assert html.startswith('<details class="pf-status-wrap" open>')
    assert "1 of 8 need attention" in html and "do the thing" in html
    assert web_app.status_panels() == (html, "")  # at the top


def test_example_groups_start_collapsed(tmp_path):
    app = build_app(tmp_path / "audit.jsonl", _fake_pools(tmp_path))
    accordions = [b for b in app.blocks.values() if type(b).__name__ == "Accordion"]
    # One outer row for the question types, then one per type: Farm 1's
    # set, then Farm 2's (Johnson Farm), shown only while Farm 2 is picked.
    assert len(accordions) == 2 * (1 + len(EXAMPLES))
    assert all(a.open is False for a in accordions)
    assert accordions[0].label == "Example questions (6 types)"
    assert accordions[1].label == "Bad field or bad year? (3)"
    johnson = accordions[1 + len(EXAMPLES)]
    # Both lists are on the page; Farm 2's is hidden with a class until picked.
    assert accordions[0].visible is True and johnson.visible is True
    assert "pf-hidden" not in accordions[0].elem_classes
    assert "pf-hidden" in johnson.elem_classes and "pf-examples-johnson" in johnson.elem_classes
    assert johnson.label == "Example questions (6 types)"
    assert accordions[2 + len(EXAMPLES)].label == "Bad field or bad year? (2)"


def test_each_farm_has_its_own_servers_started_only_when_picked(monkeypatch, tmp_path):
    monkeypatch.setattr(web_app, "answer_question", _fake_answer([]))
    made: list = []
    ask = make_ask(tmp_path / "audit.jsonl", _fake_pools(tmp_path, made))

    out = ask("Was east 80 a bad field or just a bad year?", None)  # default farm
    assert made == ["farm1a"]
    # Every answer is marked with its farm (on the card, not as another
    # badge: the farm switch in the top bar shows which one is picked).
    assert 'data-farm="farm1a"' in out[0]

    out = ask("Was east 80 a bad field or just a bad year?", None, "farm1b")
    assert made == ["farm1a", "farm1b"]  # Farm 1B only once someone picks it
    assert 'data-farm="farm1b"' in out[0] and "farm1a" not in out[0]

    ask("nonsense", None, "farm1b")  # every answer, refusals too, names its farm
    assert made == ["farm1a", "farm1b"]
    assert 'data-farm="farm1b"' in ask("nonsense", None, "farm1b")[0]


def test_farms_point_the_servers_at_their_own_records():
    farm1a, farm1b = FARMS["farm1a"], FARMS["farm1b"]
    assert farm1a.data_dir != farm1b.data_dir
    assert farm1a.confirm_store != farm1b.confirm_store
    assert farm1b.data_dir.name == "synthetic"  # the existing data, and its evals, are Farm 1B
    assert set(farm1a.server_env()) == {"FARM_DATA_DIR", "FARM_CONFIRM_STORE"}


def test_status_checks_both_farms(monkeypatch):
    monkeypatch.setattr(web_app, "check_ollama_running", lambda: (_check("Ollama", True), []))
    monkeypatch.setattr(web_app, "check_model_pulled", lambda pulled: _check("gemma", True))
    monkeypatch.setattr(preflight_cli, "check_synthetic_data", lambda d: _check("data", "clean" not in str(d)))
    monkeypatch.setattr(preflight_cli, "check_confirmed_mappings", lambda d: _check("ingest", True))
    html = web_app.status_html()
    assert "Farm 1A data generated" in html and "Farm 1B data generated" in html
    assert "--clean --out data/synthetic-clean" in html  # the fix names Farm 1A's command


def test_how_it_works_strip_is_gone(tmp_path):
    # Removed to declutter the page: the answer card and "How we checked it"
    # already show which part came from the records and which from the AI.
    import farm_web.banner as banner

    assert not hasattr(banner, "HOW_IT_WORKS_HTML")
    assert "pf-steps" not in build_app(tmp_path / "audit.jsonl").config.__repr__()


def test_examples_are_farm_question_types_only():
    # "When the AI is stopped" repeated East 80 and isn't a kind of farm
    # question; the withheld demo is East 80 under "Bad field or bad year?".
    headings = [h for h, _ in EXAMPLES]
    assert "When the AI is stopped" not in headings
    questions = [q for _, qs in EXAMPLES for q in qs]
    assert len(questions) == len(set(questions))


def test_placeholder_is_the_first_example_not_the_withheld_one(tmp_path):
    first = EXAMPLES[0][1][0]
    assert "East 80" not in first
    config = repr(build_app(tmp_path / "audit.jsonl").config)
    assert f"e.g. {first}" in config
    assert "e.g. Was East 80" not in config


def test_no_farm_description_under_the_picker(tmp_path):
    config = repr(build_app(tmp_path / "audit.jsonl").config)
    assert "pf-farm-note" not in config
    assert "Every record agrees with every other." not in config


def test_example_types_fold_under_one_row(tmp_path):
    from farm_web.app import EXAMPLES_LABEL

    assert EXAMPLES_LABEL == f"Example questions ({len(EXAMPLES)} types)"
    config = repr(build_app(tmp_path / "audit.jsonl").config)
    assert "pf-example-types" in config and EXAMPLES_LABEL in config


def test_the_withheld_example_is_third_in_its_group():
    groups = dict(EXAMPLES)
    assert groups["Bad field or bad year?"].index("Was East 80 a bad field or just a bad year?") == 2


def test_asking_the_same_question_again_reuses_its_first_context():
    from farm_web.app import context_for

    east = {"field_name": "East 80", "season": None, "intent": "bad_field_or_bad_year"}
    first = {"question": "Was East 80 a bad field or just a bad year?", "context": None}
    # The same words again: asked exactly as the first time, not as a follow-up.
    assert context_for(" Was East 80 a bad field or just a bad year? ", east, first) is None
    # A new question builds on the last answer.
    assert context_for("What about 2021?", east, first) == east
    # A repeated follow-up keeps the context it was first asked with.
    follow = {"question": "What about 2021?", "context": east}
    assert context_for("What about 2021?", {"field_name": "x"}, follow) == east
    assert context_for("", east, first) == east
    assert context_for("anything", None, None) is None


def test_clear_bumps_only_its_own_tab():
    from farm_web.app import SessionTickets

    t = SessionTickets()
    assert t.current("a") == t.current("b") == 0
    t.bump("a")
    assert t.current("a") == 1 and t.current("b") == 0


def test_enter_sends_and_every_way_of_asking_locks_the_controls(tmp_path):
    app = build_app(tmp_path / "audit.jsonl", _fake_pools(tmp_path))
    box = next(b for b in app.blocks.values() if getattr(b, "elem_id", None) == "pf-question")
    # lines=1: Gradio sends on Enter (Shift+Enter is a new line). With lines=2
    # it was the other way round.
    assert box.lines == 1 and box.max_lines == 4
    fns = [d.fn.__name__ for d in app.fns.values() if d.fn is not None]
    # button, Enter, farm switch, 15 Farm 1 examples, 11 Farm 2 examples,
    # 3 "Ask next" buttons, the map
    assert fns.count("ask_in_tab") == 2 + 1 + 15 + 11 + 3 + 1
    # each one claims its tab first, locks the controls, and releases them
    # after; so does "What would Gemma say without your records?"
    assert fns.count("compare_in_tab") == 1
    n = fns.count("ask_in_tab") + fns.count("compare_in_tab")
    assert fns.count("claim") == fns.count("lock") == fns.count("release") == n


def test_a_tab_answers_one_question_at_a_time(monkeypatch):
    from farm_web.app import BusyTabs

    busy = BusyTabs()
    assert busy.claim("a") is True
    assert busy.claim("a") is False  # Enter then a quick click: the click is refused
    assert busy.claim("b") is True  # another tab isn't held up
    busy.release("a")
    assert busy.claim("a") is True
    # A claim never released (a tab closed mid-answer) doesn't lock forever.
    monkeypatch.setattr(BusyTabs, "STALE_AFTER", 0.0)
    assert busy.claim("a") is True


def test_each_example_type_has_its_own_icon(tmp_path):
    from farm_web.app import EXAMPLE_ICONS, EXAMPLE_ICONS_CSS, example_group_class

    assert set(EXAMPLE_ICONS) == {h for h, _ in EXAMPLES}
    assert len(set(EXAMPLE_ICONS.values())) == len(EXAMPLES)  # no two alike
    app = build_app(tmp_path / "audit.jsonl", _fake_pools(tmp_path))
    groups = [b for b in app.blocks.values() if "pf-example-group" in (b.elem_classes or [])]
    for heading, _ in EXAMPLES:
        cls = example_group_class(heading)
        assert any(cls in g.elem_classes for g in groups)
        assert f".{cls} > .label-wrap" in EXAMPLE_ICONS_CSS


def test_without_farm_2_the_app_offers_its_walk_through(tmp_path):
    """Setup only makes Farm 1A; Farm 1B stays out of the picker, and a link
    offers to show how messy records are onboarded."""
    from farm_web.setup import Setup

    class OnlyFarm1:
        def tools_installed(self):
            return True

        def ollama_state(self):
            return "running", ["gemma3:4b"]

        def has_data(self, farm):
            return farm.key == "farm1a"

        def is_loaded(self, farm):
            return farm.key == "farm1a"

    setup = Setup(OnlyFarm1())
    app = build_app(tmp_path / "audit.jsonl", _fake_pools(tmp_path), setup)
    fns = {getattr(f.fn, "__name__", ""): f.fn for f in app.fns.values()}
    setup_view, main_view, mode, *rest = fns["first_view"]()
    assert main_view["visible"] is True
    picker, messy_link = rest[-2:]
    assert [k for _, k in picker["choices"]] == ["farm1a"]
    assert messy_link["visible"] is True

    setup_view, main_view, mode, html, *_ = fns["open_messy"]()
    assert setup_view["visible"] is True and mode == "messy"
    assert "Onboarding messy records" in html and "0 of 2 done" in html


def test_a_returning_visitor_skips_setup_and_nothing_restarts(tmp_path):
    """Records ready: the page opens on the app, the setup timer stays off,
    and the lookup tools aren't restarted under the servers already warming."""
    from farm_web.setup import Setup

    started: list = []

    class Ready:
        def tools_installed(self):
            return True

        def ollama_state(self):
            return "running", ["gemma3:4b"]

        def has_data(self, farm):
            return True

        def is_loaded(self, farm):
            return True

    setup = Setup(Ready(), start_farm=started.append)
    app = build_app(tmp_path / "audit.jsonl", _fake_pools(tmp_path), setup)
    first_view = next(
        fn.fn for fn in app.fns.values() if getattr(fn.fn, "__name__", "") == "first_view"
    )
    setup_view, main_view, mode, *rest = first_view()
    assert setup_view["visible"] is False and main_view["visible"] is True
    timer, _launcher_row, picker, messy_link = rest[-4:]
    assert timer.active is False
    assert [k for _, k in picker["choices"]] == ["farm1a", "farm1b", "johnson"]
    assert messy_link["visible"] is False  # Farm 1B is already onboarded
    assert setup.jobs["farm1a"].state == "idle" and started == []


def test_a_busy_port_stops_at_once_with_what_to_do(capsys):
    import socket

    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        port = taken.getsockname()[1]
        assert web_app.main(["--port", str(port), "--no-browser"]) == 1
    out = capsys.readouterr().out
    assert f"Port {port} is already in use" in out and f"--port {port + 1}" in out
    assert web_app.port_in_use_message("127.0.0.1", port) is None  # free again


def test_opening_it_twice_shows_the_running_one(capsys, monkeypatch):
    import socket

    opened = []
    monkeypatch.setattr(web_app, "already_running", lambda port: True)
    monkeypatch.setattr("webbrowser.open", opened.append)
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        port = taken.getsockname()[1]
        assert web_app.main(["--port", str(port)]) == 0
    assert "already open" in capsys.readouterr().out
    assert opened == [f"http://127.0.0.1:{port}"]


def test_the_terminal_says_plainly_that_the_app_is_open():
    text = web_app.started_message(7860)
    assert "Precision Farm is open in your browser: http://127.0.0.1:7860" in text
    assert "Leave this window open" in text and "share=True" not in text
    assert "Open http://127.0.0.1:7861 in your browser" in web_app.started_message(
        7861, browser=False
    )


def test_main_page_offers_the_desktop_icon_until_it_is_current(monkeypatch):
    state = {"exists": False, "outdated": False}
    monkeypatch.setattr(web_app.launcher, "exists", lambda: state["exists"])
    monkeypatch.setattr(web_app.launcher, "outdated", lambda: state["outdated"])
    row, _note, btn = web_app.main_launcher_view()
    assert row["visible"] and btn["value"] == "Add a desktop icon"
    state.update(exists=True, outdated=True)
    row, note, btn = web_app.main_launcher_view()
    assert row["visible"] and btn["value"] == "Update the desktop icon" and "newer" in note
    state["outdated"] = False
    row, _note, btn = web_app.main_launcher_view()
    assert not row["visible"] and not btn["visible"]
    row, note, btn = web_app.main_launcher_view("✓ Added")
    assert row["visible"] and "✓ Added" in note and not btn["visible"]


def test_switch_names_the_farm_and_its_records():
    """Farm 1A and 1B are the same farm recorded two ways, so the switch
    names the records too."""
    assert web_app.switch_label(FARMS["farm1a"]) == "Farm 1A · clean records"
    assert web_app.switch_label(FARMS["farm1b"]) == "Farm 1B · messy records"


def test_question_box_hint_is_the_picked_farms_first_example():
    from farm_host.examples import EXAMPLES, JOHNSON_EXAMPLES

    assert web_app.question_placeholder("farm1a") == f"e.g. {EXAMPLES[0][1][0]}"
    assert web_app.question_placeholder("farm1b") == f"e.g. {EXAMPLES[0][1][0]}"
    assert web_app.question_placeholder("johnson") == f"e.g. {JOHNSON_EXAMPLES[0][1][0]}"
    assert "Tree Claim" in web_app.question_placeholder("johnson")
