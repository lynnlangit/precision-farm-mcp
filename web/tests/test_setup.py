"""First-run setup in the browser (farm_web.setup), against a fake computer:
no Ollama, no generator, no servers. Each step's status, the one button's
next action, the progress count, and farm-ingest's questions asked on the page."""

import re
import threading
import time

from farm_core.confirm import ConfirmationRejected, ConfirmationRequest

from farm_web.setup import (
    DONE, FAILED, MODEL, NEXT, RUNNING, WAITING,
    Setup, Speed, describe, progress_html, question_html, time_left,
)


def _alias(raw, season, proposal, acreage, strings=()):
    subject = f"Cost ledger name {raw!r} in season {season}"
    if len(acreage) > 1:
        subject += f" has {len(acreage)} acreage candidates, not exactly 1"
    return ConfirmationRequest(
        kind="naming_drift_alias", key=f"alias:{season}:{raw}", subject=subject,
        proposal={"canonical_boundary_name": proposal}, confidence="low",
        context={"acreage_candidates": list(acreage), "string_candidates": list(strings)},
    )


SPLIT = ConfirmationRequest(
    kind="identity_event", key="split:2019", confidence="low",
    subject="split between season 2019 and 2020: ['South 160'] -> ['South 160 North', 'South 160 South']",
    proposal={"type": "split", "parent_name": "South 160",
              "child_names": ["South 160 North", "South 160 South"]},
)
HOM = _alias("Hom Corner", 2023, "Section Corner", ["Home Quarter", "Section Corner"],
             ["Section Corner", "Home Quarter", "South 160 North"])
NORTH = _alias("north eighty", 2017, "N 80", ["N 80"])


class FakeEnv:
    """A computer with nothing set up yet; each method flips one thing on."""

    def __init__(self, ollama="missing", tools=True):
        self.ollama = ollama
        self.tools = tools
        self.pulled: list[str] = []
        self.data: set[str] = set()
        self.loaded: set[str] = set()
        self.answers: dict[str, dict] = {}
        self.questions = [SPLIT, NORTH, HOM]

    free = {"tools": 50_000_000_000, "model": 50_000_000_000}
    memory = 16 * 2**30
    is_online = True

    def free_bytes(self, key):
        return self.free[key]

    def memory_bytes(self):
        return self.memory

    def online(self, key):
        return self.is_online

    def tools_installed(self):
        return self.tools

    def install_tools(self):
        for i in range(7):
            yield i, 7, f"project{i}"
        self.tools = True
        yield 7, 7, ""

    def ollama_state(self):
        return self.ollama, (self.pulled if self.ollama == "running" else [])

    def start_ollama(self):
        self.ollama = "running"

    def pull(self, model):
        for done in (0, 1_650_000_000, 3_300_000_000):
            yield "pulling", done, 3_300_000_000
        self.pulled.append(model)

    def generate(self, farm):
        self.data.add(farm.key)

    def ingest_auto(self, farm):
        self.loaded.add(farm.key)

    def ingest_asking(self, farm, ask):
        for r in self.questions:
            if r.key in self.answers:
                continue
            response = ask(r)
            if not response.approved:
                raise ConfirmationRejected("refused", r)
            self.answers[r.key] = response.answer
        self.loaded.add(farm.key)

    def count_unconfirmed(self, farm):
        return sum(r.key not in self.answers for r in self.questions)

    def has_data(self, farm):
        return farm.key in self.data

    def is_loaded(self, farm):
        return farm.key in self.loaded


def wait_for(cond, timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return
        time.sleep(0.01)
    raise AssertionError("timed out")


def by_key(setup):
    return {s.key: s for s in setup.steps() + setup.messy_steps()}


def test_a_new_computer_asks_before_installing_the_tools():
    env = FakeEnv(tools=False)
    setup = Setup(env)
    steps = setup.steps()
    # Five steps; the example farm gets ready by itself. Farm 1B's messy
    # records are optional, apart.
    assert [s.key for s in steps] == ["uv", "tools", "ollama", "model", "farm1a"]
    assert [s.key for s in setup.messy_steps()] == ["farm1b", "questions"]
    assert steps[0].status == DONE  # the page is open, so uv and the code are there
    # The one download besides the model waits for a click.
    assert steps[1].status == NEXT and steps[1].action == "Install the tools"
    assert "internet" in steps[1].detail
    assert steps[2].status == WAITING  # Ollama comes after the tools
    assert steps[4].status == WAITING and steps[4].action == ""  # nothing to click
    assert [s.status for s in steps].count(NEXT) == 1
    html = progress_html(steps)
    assert "1 of 5 done" in html and "Now: Install the tools" in html

    # Opening the app doesn't start the example farm before the tools are there.
    setup.start_example_farm()
    setup.auto_continue()
    assert setup.jobs["farm1a"].state == "idle" and "farm1a" not in env.data

    # The click installs them, then the example farm starts by itself.
    setup.do_next()
    wait_for(lambda: by_key(setup)["farm1a"].status == DONE)
    assert by_key(setup)["tools"].status == DONE and "farm1a" in env.loaded
    assert by_key(setup)["ollama"].status == NEXT
    assert by_key(setup)["ollama"].action == "I've installed Ollama"
    assert setup.records_ready() is False  # Ollama and the model still to do


def test_a_failed_install_says_why_and_offers_to_try_again():
    env = FakeEnv(tools=False)

    def offline():
        yield 0, 7, "generator"
        raise RuntimeError("Failed to fetch: no internet")

    env.install_tools = offline
    setup = Setup(env)
    setup.do("tools")
    wait_for(lambda: by_key(setup)["tools"].status == FAILED)
    step = by_key(setup)["tools"]
    assert "no internet" in step.detail and step.action == "Try again"
    assert by_key(setup)["farm1a"].status == WAITING


def test_the_one_button_walks_through_setup_then_the_optional_messy_records():
    env = FakeEnv(ollama="installed")
    started: list[str] = []
    setup = Setup(env, start_farm=started.append)

    # When the app opens, the example farm gets ready by itself: records
    # made and loaded, then its lookup tools started. No click needed.
    setup.start_example_farm()
    wait_for(lambda: by_key(setup)["farm1a"].status == DONE)
    assert "farm1a" in env.loaded and started == ["farm1a"]

    assert by_key(setup)["ollama"].action == "Start Ollama"
    setup.do_next()
    wait_for(lambda: by_key(setup)["ollama"].status == DONE)

    model = by_key(setup)["model"]
    assert model.status == NEXT and MODEL in model.action
    setup.do_next()
    wait_for(lambda: by_key(setup)["model"].status == DONE)

    assert setup.records_ready() and setup.is_complete()
    assert "Setup complete" in progress_html(setup.steps())
    assert not setup.messy_ready() and "farm1b" not in env.data

    # Optional: Farm 1B's messy records, then its questions.
    setup.do_next(messy=True)
    wait_for(lambda: by_key(setup)["farm1b"].status == DONE)
    assert by_key(setup)["questions"].status == NEXT
    setup.do_next(messy=True)
    wait_for(lambda: setup.questions.question() is not None)
    q = setup.questions.question()
    assert (q.number, q.total, q.kind) == (1, 3, "identity_event")
    setup.questions.approve()
    wait_for(lambda: (setup.questions.question() or q).number == 2)
    setup.questions.approve()
    wait_for(lambda: (setup.questions.question() or q).number == 3)

    # The wrong guess on purpose: pick the right field instead.
    q = setup.questions.question()
    assert q.proposal == "Section Corner" and "Home Quarter" in q.choices
    assert "can't tell them apart" in q.warning
    setup.questions.pick("Home Quarter")
    wait_for(lambda: setup.questions.state == "done")
    assert env.answers[HOM.key] == {"canonical_boundary_name": "Home Quarter"}
    assert setup.messy_ready()
    wait_for(lambda: started == ["farm1a", "farm1b"])  # Farm 1B's tools start by themselves
    assert setup.is_complete(setup.messy_steps())


def test_saying_no_stops_without_guessing_and_keeps_earlier_answers():
    env = FakeEnv(ollama="running")
    env.data.add("farm1b")
    setup = Setup(env)
    setup.do("questions")
    wait_for(lambda: setup.questions.question() is not None)
    setup.questions.approve()  # the split
    wait_for(lambda: (setup.questions.question() or None) and setup.questions.asked == 2)
    setup.questions.refuse()  # north eighty
    wait_for(lambda: setup.questions.state == "stopped")
    step = by_key(setup)["questions"]
    assert step.status == FAILED and "nothing was guessed" in step.detail
    assert step.action == "Start again"
    assert list(env.answers) == [SPLIT.key]  # kept

    setup.do("questions")  # only what's left is asked again
    wait_for(lambda: setup.questions.question() is not None)
    assert setup.questions.question().title.startswith("'north eighty'")
    assert setup.questions.total == 2


def test_download_progress_shows_on_the_step():
    env = FakeEnv(ollama="running")
    gate = threading.Event()
    real_pull = env.pull

    def slow_pull(model):
        for i, p in enumerate(real_pull(model)):
            yield p
            if i == 1:
                gate.wait(5)

    env.pull = slow_pull
    setup = Setup(env)
    setup.do("model")
    wait_for(lambda: by_key(setup)["model"].fraction == 0.5)
    step = by_key(setup)["model"]
    assert step.status == RUNNING and "1.6 of 3.3 GB" in step.detail
    assert setup.busy
    gate.set()
    wait_for(lambda: by_key(setup)["model"].status == DONE)


def test_a_failed_step_says_why_and_offers_to_try_again():
    env = FakeEnv(ollama="running")
    env.pulled.append(MODEL)

    def broken(farm):
        raise RuntimeError("disk full")

    env.generate = broken
    setup = Setup(env)
    setup.do("farm1a")
    wait_for(lambda: by_key(setup)["farm1a"].status == FAILED)
    step = by_key(setup)["farm1a"]
    assert "disk full" in step.detail and step.action == "Try again"


def test_questions_in_plain_words():
    col = ConfirmationRequest(
        kind="column_mapping", key="col:x", confidence="low",
        subject="Cost ledger column mapping for season 2018 (header: ('Field', 'Seed (Total $)'))",
        proposal={"cost_basis": "total_dollars"},
    )
    assert describe(col, 1, 14).title == (
        "The 2018 cost ledger: are the costs in total dollars for the field?"
    )
    assert describe(SPLIT, 2, 14).title == (
        "Between 2019 and 2020: South 160 was split into South 160 North and South 160 South?"
    )
    north = describe(NORTH, 3, 14)
    assert north.title == "'north eighty' in the 2017 cost ledger: which field is it?"
    assert north.warning == "" and north.choices == ()
    html = question_html(describe(HOM, 12, 14))
    assert "Question 12 of 14" in html and "Section Corner" in html and "⚠" in html


def test_the_current_step_opens_its_help_for_this_computer(monkeypatch):
    from farm_web import setup_help

    setup = Setup(FakeEnv())  # tools installed, Ollama not: that's the current step
    monkeypatch.setattr(setup_help.platform, "system", lambda: "Windows")
    html = progress_html(setup.steps())
    # The current step's help is open, for Windows, with Mac and Linux folded away.
    assert '<details class="pf-help" data-help="ollama_install" open>' in html
    assert "On this Windows" in html and "OllamaSetup" in html
    assert "Using Mac or Linux instead?" in html
    # Waiting steps have help too, folded; the done first step tells how to
    # open the app again, with the exact folder to go to.
    assert '<details class="pf-help" data-help="model">' in html
    assert "How to open Precision Farm again next time" in html
    assert setup_help.REPO_ROOT.name in html and "uv run --project web farm-web" in html


def test_help_per_system():
    from farm_web.setup_help import help_html, help_key, this_system

    assert this_system() in ("mac", "windows", "linux")
    assert help_key("ollama", "Install Ollama") == "ollama_install"
    assert help_key("ollama", "Start Ollama") == "ollama_start"
    mac = help_html("ollama_install", open_now=False, system="mac")
    assert " open>" not in mac.split("</summary>")[0]
    assert "On this Mac" in mac and "Applications" in mac
    linux = help_html("ollama_install", open_now=True, system="linux")
    assert "On this Linux" in linux and "install.sh" in linux and 'class="pf-copy"' in linux
    # Steps that are the same everywhere have one list, no per-system part.
    farm1a = help_html("farm1a", open_now=True)
    assert "On this" not in farm1a and "Nothing to click" in farm1a
    assert "doesn't need the internet" in farm1a
    assert "Install the tools" in help_html("tools", open_now=True)


def test_too_little_space_stops_the_download_until_there_is_room():
    env = FakeEnv(ollama="running")
    env.free = {"tools": 50_000_000_000, "model": 2_100_000_000}
    env.memory = 4 * 2**30
    setup = Setup(env)
    setup.do("model")  # the click checks first: not enough room, nothing starts
    assert setup.jobs["model"].state == "idle" and env.pulled == []
    step = by_key(setup)["model"]
    assert step.status == NEXT and step.action == "Check again"
    assert "2.1 GB of free space" in step.detail and "4.0 GB" in step.detail
    assert "4 GB of memory" in step.warning  # a warning, not a stop
    html = progress_html(setup.steps())
    assert "pf-step-warn" in html and "then click Check again" in html

    env.free["model"] = 50_000_000_000
    setup.do("model")  # "Check again": only re-checks
    assert setup.jobs["model"].state == "idle"
    step = by_key(setup)["model"]
    assert step.action.startswith("Download") and "memory" in step.warning
    setup.do("model")  # now the download itself
    wait_for(lambda: by_key(setup)["model"].status == DONE)


def test_no_internet_is_a_warning_before_and_the_reason_after_a_failure():
    env = FakeEnv(tools=False)
    env.is_online = False
    setup = Setup(env)
    setup.check("tools")
    step = by_key(setup)["tools"]
    assert step.action == "Install the tools" and "connected to the internet" in step.warning

    def offline():
        raise RuntimeError("error sending request for url (https://pypi.org/simple/...)")
        yield

    env.install_tools = offline
    setup.do("tools")
    wait_for(lambda: by_key(setup)["tools"].status == FAILED)
    step = by_key(setup)["tools"]
    assert "isn't connected to the internet" in step.detail and step.action == "Try again"


def test_time_left_follows_the_download_speed():
    now = [0.0]
    speed = Speed(lambda: now[0])
    assert speed.add(3_300_000_000, 0) is None
    now[0] = 2
    assert speed.add(3_300_000_000, 10_000_000) is None  # under 3 s: too early to say
    now[0] = 10
    rate = speed.add(3_300_000_000, 50_000_000)  # 5 MB/s
    assert rate == 5_000_000
    assert time_left(3_250_000_000, rate) == "about 11 minutes left"
    assert time_left(3_000_000_000, 500_000) == "about 1 hour 40 minutes left"
    assert time_left(100_000_000, 5_000_000) == "less than a minute left"
    assert time_left(1, None) == ""
    # A new part of the download starts its own count.
    now[0] = 11
    assert speed.add(30_000, 0) is None


def test_the_download_step_shows_time_left(monkeypatch):
    env = FakeEnv(ollama="running")
    gate = threading.Event()

    def pull(model):
        for i in range(5):
            yield "pulling", i * 20_000_000, 3_300_000_000  # 4 MB/s
        gate.wait(5)
        env.pulled.append(model)

    env.pull = pull
    setup = Setup(env)
    ticks = iter(range(0, 1000, 5))
    setup._clock = lambda: float(next(ticks))
    setup.do("model")
    wait_for(lambda: "left" in by_key(setup)["model"].detail)
    # 4 MB/s with 3.2 GB to go: about 13 minutes (the clock also ticks for other reads)
    assert re.search(r"about 1[2-4] minutes left", by_key(setup)["model"].detail)
    gate.set()


def test_johnson_farm_is_made_quietly_after_the_example_farm():
    env = FakeEnv(ollama="running")
    started: list[str] = []
    setup = Setup(env, start_farm=started.append)
    setup.start_example_farm()
    wait_for(lambda: setup.johnson_ready())
    # Made and loaded in the background: no step on the page, no click,
    # and its tools start only when a grower picks Farm 2.
    assert "johnson" in env.data and "johnson" not in started
    assert "johnson" not in by_key(setup)
    assert not setup.busy
