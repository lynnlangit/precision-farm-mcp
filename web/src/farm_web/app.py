"""Local web app for grower testing: a thin Gradio layer over farm-host.

    uv run --project web farm-web            # http://127.0.0.1:7860 on this laptop
    uv run --project web farm-web --lan      # also reachable on the shared Wi-Fi

Every question goes through farm_host.cli.answer_question, the same path the
CLI and the eval suite use, so the browser can never show an answer the
terminal wouldn't. Read-only, and every question is written to the audit log.
"""

from __future__ import annotations

import os

# Before gradio is imported: no usage analytics leave this machine.
os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")

import argparse  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402
from html import escape  # noqa: E402
from importlib.resources import files  # noqa: E402
from pathlib import Path  # noqa: E402

import gradio as gr  # noqa: E402

from farm_core.audit import AuditLog  # noqa: E402
from farm_host.cli import DEFAULT_AUDIT_LOG, AnswerResult, answer_question, fetch_field_map  # noqa: E402
from farm_host.examples import EXAMPLES, EXAMPLES_LABEL, JOHNSON_EXAMPLES, examples_for  # noqa: E402 -- shared with the "What can I ask?" answer
from farm_host.farms import DEFAULT_FARM, FARMS  # noqa: E402
from farm_host.followups import MAX_SUGGESTIONS, next_context, suggest_followups  # noqa: E402
from farm_host.server_pool import ServerPool  # noqa: E402
from farm_host.mcp_client import ServerStartTimeout  # noqa: E402
from farm_host.preflight_cli import (  # noqa: E402
    check_model_pulled,
    check_ollama_running,
    farm_checks,
)

from . import __version__, launcher  # noqa: E402
from .banner import TITLE_HTML  # noqa: E402
from .checking import CHECKING_JS  # noqa: E402
from .compare import COMPARE_JS, compare_html  # noqa: E402
from .farmmap import MAP_CLICK_JS, map_card_html  # noqa: E402
from .history import HISTORY_PATH, history_link_html, history_page, new_session_id  # noqa: E402
from .icons import EXAMPLE_ICONS, label_icons_css  # noqa: E402
from .setup import MESSY_TEXT, Setup, SetupEnv, progress_html, question_html  # noqa: E402
from .proof import PROOF_JS  # noqa: E402
from .story import STORY_JS, story_html  # noqa: E402
from farm_model.narrator import DEFAULT_MODEL  # noqa: E402
from farm_model.unaided import ask_unaided  # noqa: E402
from farm_model.ollama_settings import warm_up  # noqa: E402
from farm_model.query_schema import FollowUpContext  # noqa: E402

from .view import (  # noqa: E402
    CHECKS,
    AnswerView,
    build_view,
    checks_panel_html,
    empty_view,
    numbers_panel_html,
    with_farm,
    with_subject,
)



def switch_label(farm) -> str:
    """A farm's name on the switch in the top bar: "Farm 1A · clean
    records". Farm 1A and 1B are the same farm and the same seasons,
    recorded two ways, so the switch names the records as well."""
    return farm.label


def example_group_class(heading: str) -> str:
    return f"pf-ex-{EXAMPLE_ICONS[heading]}"


def question_placeholder(farm_key: str | None) -> str:
    """The question box's hint: the picked farm's first example question,
    so Farm 2 never suggests a Farm 1 field."""
    return f"e.g. {examples_for(farm_key)[0][1][0]}"


def example_set_classes(set_key: str, shown: bool) -> list[str]:
    """Classes for one farm's example list ("farm1" or "johnson"); the
    other farm's list is hidden with pf-hidden."""
    classes = ["pf-example-types", f"pf-examples-{set_key}"]
    return classes if shown else [*classes, "pf-hidden"]


EXAMPLE_ICONS_CSS = label_icons_css({example_group_class(h): EXAMPLE_ICONS[h] for h, _ in EXAMPLES})


def status_html() -> str:
    """The quick preflight checks (no server start, no model call), as chips."""
    ollama_check, pulled = check_ollama_running()
    checks = [ollama_check, check_model_pulled(pulled)]
    for farm in FARMS.values():
        data_check, ingest_check = farm_checks(farm)
        # Farm 1B (messy records) and Farm 2 are listed once they've been made.
        if farm.key == DEFAULT_FARM or data_check.ok:
            checks += [data_check, ingest_check]
    chips = "".join(
        f'<span class="pf-chip {"ok" if c.ok else "bad"}" title="{escape(c.detail)}">'
        f"{escape(c.name)}</span>"
        for c in checks
    )
    fixes = [c for c in checks if not c.ok and c.fix]
    fix_list = (
        '<ul class="pf-fixes">'
        + "".join(f"<li><strong>{escape(c.name)}:</strong> {escape(c.fix)}</li>" for c in fixes)
        + "</ul>"
        if fixes
        else ""
    )
    # Collapsed to one line at the bottom of the page when everything is
    # ready; at the top, open, when something needs fixing, so a problem is
    # never hidden.
    failing = sum(1 for c in checks if not c.ok)
    if failing:
        summary = f"{failing} of {len(checks)} need attention"
        cls, open_attr = "bad", " open"
    else:
        summary = f"{len(checks)} of {len(checks)}"
        cls, open_attr = "ok", ""
    return (
        f'<details class="pf-status-wrap"{open_attr}>'
        f'<summary><span class="pf-status-label">Prerequisites loaded</span>'
        f'<span class="pf-chip {cls}">{summary}</span></summary>'
        f'<div class="pf-status">{chips}</div>{fix_list}</details>'
    )


def status_panels() -> tuple[str, str]:
    """(top, bottom): the prerequisites go at the top only when one fails."""
    html = status_html()
    return (html, "") if " open>" in html else ("", html)


def _panels(view: AnswerView, answered: bool = True) -> tuple:
    """The answer card, the two folded panels below it, and whether those
    panels show at all (not before the first answer: nothing to fold yet)."""
    return (
        view.answer_html,
        checks_panel_html(view),
        numbers_panel_html(view),
        gr.update(visible=answered),
    )


def _followup_updates(suggestions: list[str]) -> list:
    """One update for the heading, then one per suggestion button slot."""
    heading = gr.update(visible=False)  # no heading any more: the chips speak for themselves
    buttons = [
        gr.update(value=suggestions[i], visible=True)
        if i < len(suggestions)
        else gr.update(value="", visible=False)
        for i in range(MAX_SUGGESTIONS)
    ]
    return [heading, *buttons]


def _context_dump(context: FollowUpContext | None) -> dict | None:
    return context.model_dump(mode="json") if context is not None else None


class FarmPools:
    """One ServerPool per farm, each started the first time it's needed.

    Farm 1A's servers start when the app opens; Farm 1B's start when someone
    first picks it (about 7 s, once), so a session that never switches
    farms never pays for the second set."""

    def __init__(self, audit_log_path: Path, factory=None):
        # UV_OFFLINE: setup's "Install the tools" step already installed every
        # server's add-ons, so starting one never needs the internet.
        audit_env = {"FARM_AUDIT_LOG": str(audit_log_path.resolve()), "UV_OFFLINE": "1"}
        self._factory = factory or (
            lambda farm: ServerPool(env_overrides={**audit_env, **farm.server_env()})
        )
        self._pools: dict[str, object] = {}
        self._lock = threading.Lock()

    def get(self, farm_key: str):
        with self._lock:
            if farm_key not in self._pools:
                self._pools[farm_key] = self._factory(FARMS[farm_key])
            return self._pools[farm_key]

    def farm_map(self, farm_key: str, context: FollowUpContext | None = None) -> str:
        """The whole-farm map card (nothing selected), for the page before
        the first answer, after New subject, and beside a refusal. Waits for
        the farm's servers; the placeholder card if they can't be reached."""
        try:
            data = self.get(farm_key).run(lambda fleet: fetch_field_map(fleet))
        except Exception:  # noqa: BLE001 -- the map is extra
            data = None
        return map_card_html(data, context)

    def warm(self, farm_key: str) -> None:
        """Start that farm's servers in the background, if not started yet."""
        pool = self.get(farm_key)
        if hasattr(pool, "start_in_background"):  # a no-op once its servers are up
            pool.start_in_background()

    def restart(self, farm_key: str) -> None:
        """Stop that farm's servers if running, then start them again and
        wait until they're ready. Setup calls this once the records exist,
        so no server keeps whatever it saw before they did."""
        pool = self.get(farm_key)
        if hasattr(pool, "close"):
            pool.close()
        if hasattr(pool, "start"):
            pool.start()


def _farm_key(value: str | None) -> str:
    return value if value in FARMS else DEFAULT_FARM


def context_for(
    question: str | None, context_state: dict | None, last_ask: dict | None
) -> dict | None:
    """The follow-up context a question is asked with.

    Pressing "Ask" again on the question that is already
    answered asks it again exactly as before -- with the context that
    question was first asked with, not as a follow-up to its own answer.
    Without this, the second press sent the parser a different prompt (the
    question plus "the last answer was about East 80 ..."), so the same
    words could come back as a different answer."""
    q = (question or "").strip()
    if last_ask and q and q == last_ask.get("question"):
        return last_ask.get("context")
    return context_state


class SessionTickets:
    """A counter per browser tab, bumped by Clear.

    An answer still being looked up when Clear is pressed can't be stopped
    (Gradio lets a running function finish), so it checks its ticket when it
    comes back and is dropped if Clear was pressed meanwhile -- otherwise it
    would land on a page the grower just cleared, with an empty box."""

    def __init__(self):
        self._tickets: dict[str, int] = {}
        self._lock = threading.Lock()

    def current(self, session: str) -> int:
        with self._lock:
            return self._tickets.get(session, 0)

    def bump(self, session: str) -> None:
        with self._lock:
            self._tickets[session] = self._tickets.get(session, 0) + 1


class BusyTabs:
    """Which browser tabs have a question being answered right now.

    Every way of asking first claims its tab here, on the server; a second
    claim while the first question is still being answered is refused, so
    Enter followed by a quick click (two different events, which Gradio
    doesn't stop on its own) sends the question once, not twice. A claim
    older than STALE_AFTER seconds is ignored, so a tab can never stay
    locked for good."""

    STALE_AFTER = 600.0

    def __init__(self):
        self._since: dict[str, float] = {}
        self._lock = threading.Lock()

    def claim(self, session: str) -> bool:
        now = time.monotonic()
        with self._lock:
            since = self._since.get(session)
            if since is not None and now - since < self.STALE_AFTER:
                return False
            self._since[session] = now
            return True

    def release(self, session: str) -> None:
        with self._lock:
            self._since.pop(session, None)


ASK_LABEL = "Ask"
# The "New subject" button lives in the answer card's "Talking about:" line,
# which is plain HTML; this passes its click on to the hidden Clear button,
# so starting over has exactly one handler.
NEW_SUBJECT_JS = """<script>
document.addEventListener('click', (e) => {
  if (e.target.closest && e.target.closest('.pf-newsub')) {
    document.getElementById('pf-clear')?.click();
  }
});
</script>"""
# The step-by-step help under each setup step: the page redraws the steps
# every second while setup runs, so remember which help panels the farmer
# opened or closed themselves and keep them that way. Also the Copy buttons
# beside commands.
SETUP_HELP_JS = """<script>
(() => {
  const chosen = {};
  document.addEventListener('click', (e) => {
    const summary = e.target.closest && e.target.closest('details[data-help] > summary');
    if (summary) {
      const d = summary.parentElement;
      chosen[d.dataset.help] = !d.open;  // the state it's about to have
      return;
    }
    const copy = e.target.closest && e.target.closest('.pf-copy');
    if (copy) {
      const done = (label) => {
        copy.textContent = label;
        setTimeout(() => { copy.textContent = 'Copy'; }, 2000);
      };
      const fallback = () => {
        // Older or stricter browsers: copy through a hidden text box; if
        // even that's refused, select the command so it can be copied by hand.
        const box = document.createElement('textarea');
        box.value = copy.dataset.copy;
        document.body.appendChild(box);
        box.select();
        const ok = document.execCommand && document.execCommand('copy');
        box.remove();
        if (ok) return done('Copied');
        const code = copy.previousElementSibling;
        const range = document.createRange();
        range.selectNodeContents(code);
        getSelection().removeAllRanges();
        getSelection().addRange(range);
        done('Selected: now copy it');
      };
      if (navigator.clipboard) {
        navigator.clipboard.writeText(copy.dataset.copy).then(() => done('Copied'), fallback);
      } else {
        fallback();
      }
    }
  });
  new MutationObserver(() => {
    document.querySelectorAll('details[data-help]').forEach((d) => {
      const want = chosen[d.dataset.help];
      if (want !== undefined && d.open !== want) d.open = want;
    });
  }).observe(document.documentElement, { childList: true, subtree: true });
})();
</script>"""
LOCK_NOW_JS = """() => {
  document.querySelectorAll('#pf-ask, #pf-question textarea').forEach((el) => {
    el.disabled = true;
  });
  return [];
}"""
BUSY_LABEL = "Looking it up..."


def make_ask(
    audit_log_path: Path, pools: FarmPools | None = None, session_id: str | None = None
):
    """The handler for one question. Gradio state holds only the follow-up
    context (field, season, question type) and the picked farm -- never the
    answers themselves.

    `pools` keeps each farm's MCP servers running between questions (see
    farm_host.server_pool); without one, one is created here.

    Every question this handler answers is logged with the same
    `session_id`: one run of the app is one session on the Question flow page."""
    session_id = session_id or new_session_id()
    audit_log = AuditLog(audit_log_path)
    pools = pools or FarmPools(audit_log_path)

    def ask(question: str, context_state: dict | None = None, farm_key: str | None = None) -> tuple:
        farm = FARMS[_farm_key(farm_key)]
        pool = pools.get(farm.key)
        server_env = {"FARM_AUDIT_LOG": str(audit_log_path.resolve()), **farm.server_env()}
        context = FollowUpContext.model_validate(context_state) if context_state else None
        question = (question or "").strip()
        if not question:
            return (
                *_panels(empty_view(), answered=False),
                _context_dump(context),
                *_followup_updates([]),
                pools.farm_map(farm.key, context),
            )
        try:
            # Runs on the pool's event loop, against servers that are already
            # running; the answer path itself is the CLI's answer_question.
            result = pool.run(
                lambda fleet: answer_question(
                    question,
                    audit_log,
                    env_overrides=server_env,
                    context=context,
                    fleet=fleet,
                    source="web",
                    farm=farm.key,
                    session_id=session_id,
                )
            )
        except ServerStartTimeout as e:
            result = AnswerResult(text=str(e), ok=False, refusal_kind="server_timeout")
        except Exception as e:  # noqa: BLE001 -- show a grower a sentence, not a traceback
            result = AnswerResult(
                text=(
                    "Something went wrong on this computer while looking that up. "
                    f"Run `uv run --project host farm-preflight` to check the setup. ({e})"
                ),
                ok=False,
                refusal_kind="error",
            )
        new_context = next_context(result, context)
        view = with_farm(with_subject(build_view(result), new_context), farm)
        # The map beside the answer: the asked-about field picked out, or
        # the whole farm when the answer has no map of its own (a refusal).
        map_html = (
            map_card_html(result.field_map, new_context)
            if result.field_map
            else pools.farm_map(farm.key, new_context)
        )
        ask.last = (question, result)
        return (
            *_panels(view),
            _context_dump(new_context),
            *_followup_updates(suggest_followups(result)),
            map_html,
        )

    def compare(last: tuple[str, AnswerResult] | None) -> str:
        """ "Same question, two ways" for an answer `ask` gave: Gemma asked
        the question alone, checked against that answer's records, and
        logged after it on the Question flow page."""
        if last is None:
            return ""
        question, result = last
        if not result.ok or result.narration is None or not result.payload:
            return ""
        unaided = ask_unaided(question, result.payload)
        audit_log.log(
            "unaided_answer",
            question=question,
            text=unaided.text,
            reachable=unaided.reachable,
            failed_checks=list(unaided.failed_checks),
            ungrounded_numbers=list(unaided.ungrounded_numbers),
            source="web",
            session_id=session_id,
        )
        return compare_html(question, result, unaided, CHECKS)

    ask.last = None
    ask.compare = compare
    return ask


def make_setup(audit_log_path: Path, pools: FarmPools) -> Setup:
    return Setup(SetupEnv(audit_log_path), start_farm=pools.restart)


MESSY_LABEL = "See how messy records are onboarded"


def build_app(
    audit_log_path: Path = DEFAULT_AUDIT_LOG,
    pools: FarmPools | None = None,
    setup: Setup | None = None,
) -> gr.Blocks:
    pools = pools or FarmPools(audit_log_path)
    setup = setup or make_setup(audit_log_path, pools)
    ask = make_ask(audit_log_path, pools)
    empty = empty_view()

    with gr.Blocks(title="Precision Farm", analytics_enabled=False) as app:

        # First-run setup: shown instead of the app until Farm 1A's records
        # are in. Also the optional "messy records" walk-through (Farm 1B).
        # Until the page has checked this computer (a moment), it says so.
        mode = gr.State("setup")  # "setup" | "messy", per browser tab
        with gr.Column(visible=True, elem_classes="pf-setup-view") as setup_view:
            gr.HTML(TITLE_HTML)
            setup_html = gr.HTML(
                '<div class="pf-setup"><p class="pf-setup-h">Checking this computer...</p>'
                '<div class="pf-step-bar pf-step-bar-busy"><span></span></div></div>'
            )
            next_btn = gr.Button("", variant="primary", visible=False, elem_id="pf-setup-next")
            with gr.Column(visible=False, elem_classes="pf-question") as q_view:
                q_html = gr.HTML()
                with gr.Row():
                    yes_btn = gr.Button("Yes, that's right", variant="primary", elem_id="pf-q-yes")
                    no_btn = gr.Button("No", elem_id="pf-q-no")
                pick = gr.Radio(
                    choices=[], label="No, it's:", visible=False, elem_id="pf-q-pick"
                )
            start_btn = gr.Button(
                "Start asking", variant="primary", visible=False, elem_id="pf-setup-done"
            )
            messy_btn = gr.Button(
                f"Optional: {MESSY_LABEL}", visible=False, elem_id="pf-setup-messy"
            )
            # A desktop icon, so next time is one double-click, no terminal.
            with gr.Row(elem_classes="pf-launcher") as launcher_row:
                launcher_note = gr.HTML()
                launcher_btn = gr.Button(
                    "Add a desktop icon", size="sm", visible=False, elem_id="pf-launcher"
                )
            timer = gr.Timer(1.0, active=False)

        with gr.Column(visible=False) as main_view:
            status_top, status_bottom, farm_picker, messy_link, farm_map = _build_main(
                app, ask, pools, empty
            )

        setup_outputs = [
            setup_html, next_btn, q_view, q_html, yes_btn, no_btn, pick, start_btn, messy_btn, timer,
            launcher_row,
        ]

        def render_setup(current: str = "setup", auto: bool = True) -> list:
            # `auto` means setup is on screen. Only then does the page keep
            # refreshing and start the lookup tools: a returning visitor's
            # servers are already starting and mustn't be restarted under them.
            messy = current == "messy"
            if auto and not messy:
                setup.auto_continue()
            steps = setup.messy_steps() if messy else setup.steps()
            complete = setup.is_complete(steps)
            nxt = next(
                (s for s in steps if s.status in ("next", "failed") and s.action), None
            )
            q = setup.questions.question() if messy else None
            return [
                progress_html(steps, MESSY_TEXT) if messy else progress_html(steps),
                gr.update(value=nxt.action if nxt else "", visible=nxt is not None and q is None),
                gr.update(visible=q is not None),
                question_html(q) if q else "",
                gr.update(value="Yes, that's right" if q and q.kind == "naming_drift_alias" else "Yes"),
                gr.update(value="None of these" if q and q.choices else "No"),
                gr.update(choices=list(q.choices) if q else [], value=None,
                          visible=bool(q and q.choices)),
                gr.update(
                    visible=complete or (messy and not setup.busy),
                    value="Start asking" if not messy else (
                        "Ask Farm 1B's records" if complete else "Back to asking"
                    ),
                    variant="primary" if complete else "secondary",
                ),
                gr.update(visible=complete and not messy and not setup.messy_ready()),
                gr.Timer(active=auto and (setup.busy or not complete)),
                gr.update(visible=not messy),  # the desktop icon offer: setup only
            ]

        def app_extras(farm: str | None = None) -> list:
            """The farm picker (Farm 1B only once it's onboarded, Farm 2 once
            it's made) and the link to Farm 1B's walk-through (until then)."""
            messy_ready = setup.messy_ready()
            ready = {"farm1b": messy_ready, "johnson": setup.johnson_ready()}
            choices = [(switch_label(f), f.key) for f in FARMS.values() if ready.get(f.key, True)]
            value = farm if farm in [k for _, k in choices] else DEFAULT_FARM
            return [
                gr.update(choices=choices, value=value),
                gr.update(visible=not messy_ready),
            ]

        def first_view() -> list:
            show_setup = not setup.records_ready()
            return [
                gr.update(visible=show_setup),
                gr.update(visible=not show_setup),
                "setup",
                *render_setup("setup", auto=show_setup),
                *app_extras(),
            ]

        def open_messy() -> list:
            return [gr.update(visible=True), gr.update(visible=False), "messy",
                    *render_setup("messy")]

        def do_next(current: str) -> list:
            setup.do_next(messy=current == "messy")
            return render_setup(current)

        def approve(current: str) -> list:
            setup.questions.approve()
            return render_setup(current)

        def refuse(current: str) -> list:
            setup.questions.refuse()
            return render_setup(current)

        def picked(field: str, current: str) -> list:
            setup.questions.pick(field)
            return render_setup(current)

        def finish(current: str) -> list:
            # Straight from Farm 1B's walk-through: show Farm 1B's records.
            farm = "farm1b" if current == "messy" and setup.messy_ready() else None
            return [gr.update(visible=False), gr.update(visible=True), gr.Timer(active=False),
                    *status_panels(), *app_extras(farm), pools.farm_map(farm or DEFAULT_FARM)]

        def launcher_view(message: str = "") -> list:
            there = launcher.exists()
            if message:
                note = f'<p class="pf-launcher-note">{message}</p>'
            elif there:
                note = (
                    '<p class="pf-launcher-note">Next time, double-click <strong>'
                    f"{launcher.NAME}</strong> on your desktop to open it.</p>"
                )
            else:
                note = (
                    '<p class="pf-launcher-note">Next time, open Precision Farm with one '
                    "double-click, without typing anything:</p>"
                )
            return [note, gr.update(visible=not there)]

        def add_launcher() -> list:
            try:
                done = launcher.create()
            except Exception as e:  # noqa: BLE001 -- shown on the page
                return launcher_view(
                    f"Couldn't add the icon ({escape(str(e))}). The step-by-step help under "
                    "the first step shows how to open Precision Farm by hand."
                )
            return launcher_view(f"✓ {done} Next time, double-click it to open Precision Farm.")

        launcher_btn.click(add_launcher, outputs=[launcher_note, launcher_btn], queue=False)
        app.load(launcher_view, outputs=[launcher_note, launcher_btn], queue=False)

        setup_events = dict(outputs=setup_outputs, concurrency_limit=None, show_progress="hidden")
        next_btn.click(do_next, inputs=mode, **setup_events)
        yes_btn.click(approve, inputs=mode, **setup_events)
        no_btn.click(refuse, inputs=mode, **setup_events)
        pick.input(picked, inputs=[pick, mode], **setup_events)
        timer.tick(render_setup, inputs=mode, **setup_events)
        start_btn.click(
            finish,
            inputs=mode,
            outputs=[setup_view, main_view, timer, status_top, status_bottom, farm_picker,
                     messy_link, farm_map],
            queue=False,
        )
        view_outputs = [setup_view, main_view, mode, *setup_outputs]
        messy_btn.click(open_messy, outputs=view_outputs, queue=False)
        messy_link.click(open_messy, outputs=view_outputs, queue=False)
        app.load(first_view, outputs=[*view_outputs, farm_picker, messy_link],
                 concurrency_limit=None, show_progress="hidden")
        # The whole farm on the map, once its records are in. Separate from
        # first_view, so the page doesn't wait for the lookup tools to start.
        app.load(
            lambda: pools.farm_map(DEFAULT_FARM) if setup.records_ready() else gr.skip(),
            outputs=farm_map, concurrency_limit=None, show_progress="hidden",
        )
    return app


def _build_main(app: gr.Blocks, ask, pools: FarmPools, empty: AnswerView) -> tuple:
    """The grower app itself: the farm picker, question box, answer and
    panels. Returns what setup updates: the two prerequisite lines, the farm
    picker, and the link to the messy-records walk-through."""
    top_status, bottom_html = status_panels()
    status_top = gr.HTML(top_status)

    # The bar across the top: the title and the farm switch, then the
    # question box and Ask on a line of their own (long questions have to
    # fit). Under it the example questions, folded; then the farm map
    # (the picture leads) and the answer beside it, with its two folded
    # panels right under it.
    with gr.Row(equal_height=True, elem_classes="pf-topbar"):
        gr.HTML(TITLE_HTML, elem_classes="pf-topbar-title", min_height=0)
        with gr.Column(scale=0, min_width=0, elem_classes="pf-farm-col"):
            farm_picker = gr.Radio(
                choices=[(switch_label(f), f.key) for f in FARMS.values()],
                value=DEFAULT_FARM,
                show_label=False,
                container=False,
                elem_classes="pf-farm-picker",
            )
            messy_link = gr.Button(
                f"{switch_label(FARMS['farm1b'])} (see how they're onboarded)", size="sm", visible=False,
                elem_classes="pf-messy-link", elem_id="pf-messy-link",
            )
        # One line that grows to four: Enter asks, Shift+Enter starts a
        # new line. (With lines=2, Gradio made Enter a new line and
        # Shift+Enter send -- the opposite of every chat box.)
        question = gr.Textbox(
            show_label=False,
            placeholder=question_placeholder(DEFAULT_FARM),
            lines=1,
            max_lines=4,
            autofocus=True,
            scale=4,
            container=False,
            elem_id="pf-question",
        )
        ask_btn = gr.Button(ASK_LABEL, variant="primary", scale=0, min_width=96, elem_id="pf-ask")
    # Pressed through "New subject" in the answer card (see
    # NEW_SUBJECT_JS); never shown itself.
    clear_btn = gr.Button("Clear", elem_id="pf-clear", elem_classes="pf-hidden")
    # A click on the map or a year in the picture lands here (see
    # farmmap.MAP_CLICK_JS); never shown.
    map_pick = gr.Textbox(elem_id="pf-map-pick", elem_classes="pf-hidden",
                          show_label=False, container=False)
    map_go = gr.Button("Ask from map", elem_id="pf-map-go", elem_classes="pf-hidden")
    example_buttons: list[tuple[gr.Button, str]] = []
    # One folded line holds the question types; each type folds again
    # over its questions. Farm 2 (Johnson Farm) has its own fields, so its
    # own examples: one set shows at a time, for the farm picked. Both are
    # always on the page (hidden with a class, not visible=False, which
    # leaves a block out of the page), so the static demo's capture has both.
    example_sets = {}
    for set_key, examples in (("farm1", EXAMPLES), ("johnson", JOHNSON_EXAMPLES)):
        with gr.Accordion(
            EXAMPLES_LABEL, open=False,
            elem_classes=example_set_classes(set_key, shown=set_key == "farm1"),
        ) as example_sets[set_key]:
            for heading, qs in examples:
                with gr.Accordion(
                    f"{heading} ({len(qs)})",
                    open=False,
                    elem_classes=["pf-example-group", example_group_class(heading)],
                ):
                    with gr.Column(elem_classes="pf-examples-group"):
                        for q in qs:
                            b = gr.Button(q, size="sm", elem_classes="pf-example")
                            example_buttons.append((b, q))
    # "Same question, two ways": shown over the map and the answer while it
    # holds a comparison (see compare.COMPARE_JS); the answer card's link
    # presses the hidden button.
    compare_view = gr.HTML("", elem_id="pf-compare")
    compare_go = gr.Button("Compare", elem_id="pf-compare-go", elem_classes="pf-hidden")
    # The season story: drawn with every answer that has a field, and shown
    # over the map and the answer only when the grower opens it from the
    # answer card (see story.STORY_JS). Needs no lookup of its own.
    story_view = gr.HTML("", elem_id="pf-story")
    with gr.Row(equal_height=False, elem_classes="pf-main-row"):
        with gr.Column(scale=7, min_width=340, elem_classes="pf-map-col"):
            farm_map = gr.HTML(map_card_html(None), elem_id="pf-map")
        with gr.Column(scale=5, min_width=320, elem_classes="pf-answer-col"):
            answer = gr.HTML(empty.answer_html, elem_id="pf-answer")
            # Kept for the follow-up plumbing; the suggestions need no heading.
            followup_heading = gr.HTML("", visible=False)
            with gr.Row(elem_classes="pf-followups-group"):
                followup_buttons = [
                    gr.Button("", elem_classes="pf-example pf-next", visible=False)
                    for _ in range(MAX_SUGGESTIONS)
                ]
                # A quiet answer shows the first suggestion; this unfolds the
                # others and the example questions (static/proof.js). The
                # stylesheet hides it when there is no answer.
                gr.Button("More \u25be", elem_id="pf-more")
            # Folded to one line each, right under the answer they explain;
            # hidden until there is one.
            with gr.Column(visible=False, elem_classes="pf-details") as details_row:
                checks = gr.HTML(checks_panel_html(empty), elem_id="pf-checks")
                figures = gr.HTML(numbers_panel_html(empty), elem_id="pf-numbers")

    # Follow-up context: the last verified answer's field, season and
    # question type. Per browser tab; Clear resets it.
    context_state = gr.State(None)
    # The question last sent and the context it was sent with, so asking
    # the same question again repeats it exactly (see context_for).
    last_ask = gr.State(None)
    panels = [answer, checks, figures, details_row]
    outputs = [
        *panels, context_state, followup_heading, *followup_buttons, farm_map, last_ask,
        compare_view, story_view,
    ]
    inputs = [question, context_state, farm_picker, last_ask]
    tickets = SessionTickets()
    story_keys = iter(range(1, 1 << 62))

    def _story_for(last: tuple | None, farm_key: str | None) -> str:
        """The season story page for this answer's field ("" for none), with
        the season the answer is about picked out."""
        if not last:
            return ""
        _q, res = last
        query = res.query if res.ok else None
        return story_html(
            res.field_map,
            highlight=getattr(query, "season", None),
            farm_name=FARMS[_farm_key(farm_key)].name,
            key=str(next(story_keys)),
        )

    # The last answer per browser tab, for "Same question, two ways".
    answers: dict[str, tuple | None] = {}

    def ask_in_tab(q, ctx, farm_key, last, request: gr.Request):
        session = request.session_hash or ""
        ticket = tickets.current(session)
        used = context_for(q, ctx, last)
        result = ask(q, used, farm_key)
        if tickets.current(session) != ticket:  # Clear was pressed meanwhile
            return [gr.skip()] * len(outputs)
        asked = (q or "").strip()
        new_last = {"question": asked, "context": used} if asked else None
        answers[session] = getattr(ask, "last", None)
        # A new answer drops the last comparison: it was about another one.
        story = _story_for(answers[session], farm_key) if asked else ""
        return [*result, new_last, "", story]

    # While a question is being answered, the box and every control
    # that would ask another question are locked, and the button says
    # so. Before this, a second click was silently dropped (Gradio ignores a click while
    # that button's last one is still running), and an example or a new
    # question typed meanwhile left the box showing one question and the
    # answer panel another.
    ask_controls = [
        ask_btn,
        question,
        farm_picker,
        *(b for b, _ in example_buttons),
        *followup_buttons,
    ]

    def lock():
        return [gr.update(value=BUSY_LABEL, interactive=False)] + [
            gr.update(interactive=False) for _ in ask_controls[1:]
        ]

    def unlock():
        return [gr.update(value=ASK_LABEL, interactive=True)] + [
            gr.update(interactive=True) for _ in ask_controls[1:]
        ]

    ask_events = []
    busy = BusyTabs()

    def claim(request: gr.Request):
        # Raising stops the rest of this event's chain; invisible, because
        # the grower already sees "Looking it up..." for the first one.
        if not busy.claim(request.session_hash or ""):
            raise gr.Error("Already answering a question", visible=False,
                           print_exception=False)

    def release(request: gr.Request):
        busy.release(request.session_hash or "")
        return unlock()

    def ask_chain(trigger, fill=None, fill_inputs=None, fill_outputs=None, js=None):
        """claim -> (put the question in the box) -> lock -> ask -> unlock."""
        event = trigger(claim, queue=False, js=js)
        if fill is not None:
            event = event.success(fill, inputs=fill_inputs, outputs=fill_outputs, queue=False)
        asked = event.success(lock, outputs=ask_controls, queue=False).success(
            ask_in_tab, inputs=inputs, outputs=outputs
        )
        ask_events.append(asked)
        asked.then(release, outputs=ask_controls, queue=False)

    # The two ways a typed question is sent, exactly once each: the
    # button, and Enter in the box. Typing, clicking away or pasting
    # sends nothing. LOCK_NOW_JS greys both out in the browser at once,
    # before the server's lock arrives.
    ask_chain(ask_btn.click, js=LOCK_NOW_JS)
    ask_chain(question.submit, js=LOCK_NOW_JS)

    # "What would Gemma say without your records?": one more model call, so
    # the controls lock as they do for a question.
    def compare_in_tab(request: gr.Request):
        compare = getattr(ask, "compare", None)
        return compare(answers.get(request.session_hash or "")) if compare else ""

    compared = (
        compare_go.click(claim, queue=False)
        .success(lock, outputs=ask_controls, queue=False)
        .success(compare_in_tab, outputs=compare_view)
    )
    compared.then(release, outputs=ask_controls, queue=False)

    def switch_farm(farm_key: str, current_question: str):
        # Start the other farm's servers now, and drop the follow-up
        # context: it described an answer from the other farm's records.
        pools.warm(_farm_key(farm_key))
        return None, None

    def show_examples(farm_key: str):
        johnson = _farm_key(farm_key) == "johnson"
        return (
            gr.update(elem_classes=example_set_classes("farm1", shown=not johnson)),
            gr.update(elem_classes=example_set_classes("johnson", shown=johnson)),
            gr.update(placeholder=question_placeholder(_farm_key(farm_key))),
        )

    farm_picker.change(
        show_examples, inputs=farm_picker,
        outputs=[example_sets["farm1"], example_sets["johnson"], question], queue=False,
    )

    # Then ask the same question again, so the two farms' answers can be
    # compared directly; with an empty box, just reset the panels.
    # .input, not .change: only a grower's own pick asks again.
    ask_chain(
        farm_picker.input,
        fill=switch_farm,
        fill_inputs=[farm_picker, question],
        fill_outputs=[context_state, last_ask],
    )
    for b, q in example_buttons:
        ask_chain(b.click, fill=lambda q=q: q, fill_outputs=question)
    for b in followup_buttons:
        # The button's own label is the question it asks.
        ask_chain(b.click, fill=lambda label: label, fill_inputs=b, fill_outputs=question)
    # A field on the map, or a year in the picture: its question, put
    # in the box by the page script, asked like an example.
    ask_chain(map_go.click, fill=lambda q: q, fill_inputs=map_pick, fill_outputs=question)

    # Registered after every ask above, so it cancels all of them.
    others = [c for c in ask_controls if c is not question]

    def clear(farm_key: str | None, request: gr.Request):
        tickets.bump(request.session_hash or "")
        busy.release(request.session_hash or "")
        answers.pop(request.session_hash or "", None)
        unlocked = dict(zip(map(id, ask_controls), unlock()))
        return (
            gr.update(value="", interactive=True),
            *_panels(empty_view(), answered=False),
            None,
            *_followup_updates([]),
            pools.farm_map(_farm_key(farm_key)),
            None,
            "",  # no comparison either
            "",  # nor a season story
            *(unlocked[id(c)] for c in others),
        )

    clear_btn.click(
        clear,
        inputs=[farm_picker],
        outputs=[question, *outputs, *others],
        cancels=ask_events,
        queue=False,
    )
    # One quiet footer line: the prerequisites (opens itself at the top
    # instead when one fails), what the app is, Question flow, and the
    # desktop icon offer when there's no icon yet.
    with gr.Row(elem_classes="pf-footer"):
        status_bottom = gr.HTML(bottom_html, min_height=0)
        gr.HTML(
            f'<p class="pf-footer-text">Precision Farm v{escape(__version__)} &middot; runs on this '
            "computer &middot; looks back, never predicts or recommends "
            f"&middot; {history_link_html()}</p>",
            min_height=0,
        )
        # The setup page's desktop icon offer, for people who skipped setup
        # (their records were already in) or have an icon from an older version.
        with gr.Row(visible=False, elem_classes="pf-launcher pf-launcher-main") as icon_row:
            icon_note = gr.HTML(min_height=0)
            icon_btn = gr.Button("", size="sm", elem_id="pf-launcher-main")
    app.load(status_panels, outputs=[status_top, status_bottom])

    def add_icon() -> list:
        try:
            done = launcher.create()
        except Exception as e:  # noqa: BLE001 -- shown on the page
            return main_launcher_view(f"Couldn't add the icon ({escape(str(e))}).")
        return main_launcher_view(f"✓ {done} Next time, double-click it to open Precision Farm.")

    icon_outputs = [icon_row, icon_note, icon_btn]
    icon_btn.click(add_icon, outputs=icon_outputs, queue=False)
    app.load(main_launcher_view, outputs=icon_outputs, queue=False)
    return status_top, status_bottom, farm_picker, messy_link, farm_map


def main_launcher_view(message: str = "") -> list:
    """[row, note, button] for the main page's desktop icon offer: hidden
    when the icon is there and current, "Update" when it's from an older
    version, "Add" when there's none; a message after a click."""
    note = '<p class="pf-launcher-note">{}</p>'
    if message:
        return [gr.update(visible=True), note.format(message), gr.update(visible=False)]
    if launcher.outdated():
        return [
            gr.update(visible=True),
            note.format("A newer desktop icon is ready, with the Precision Farm picture:"),
            gr.update(value="Update the desktop icon", visible=True),
        ]
    if launcher.exists():
        return [gr.update(visible=False), "", gr.update(visible=False)]
    return [
        gr.update(visible=True),
        note.format("&middot;"),
        gr.update(value="Add a desktop icon", visible=True),
    ]


def add_history_route(server, audit_log_path: Path) -> None:
    """Question flow (farm_web.history) at /history, on the same local
    server as the app: a plain page, read fresh from the audit log on every
    visit. Put first, so none of Gradio's own routes can answer it."""
    from fastapi.responses import HTMLResponse

    def history(session: str | None = None) -> HTMLResponse:
        return HTMLResponse(history_page(audit_log_path, session))

    server.add_api_route(HISTORY_PATH, history, methods=["GET"], include_in_schema=False)
    routes = server.router.routes
    routes.insert(0, routes.pop())


def theme() -> gr.themes.Base:
    wheat = gr.themes.Color(
        c50="#fbf5e6", c100="#f6e9c8", c200="#eed79a", c300="#e6c46c", c400="#dfb352",
        c500="#d9a441", c600="#b98829", c700="#9a6a1c", c800="#7a5216", c900="#5c3d11",
        c950="#3a260a", name="wheat",
    )
    system_sans = (
        "ui-sans-serif", "system-ui", "-apple-system", "Segoe UI", "Roboto", "sans-serif"
    )
    return gr.themes.Base(
        primary_hue=wheat,
        # One size up from Gradio's default: read from the back of a room,
        # on a projector, by people who left their reading glasses in the truck.
        text_size=gr.themes.sizes.text_lg,
        secondary_hue=gr.themes.colors.blue,
        neutral_hue=gr.themes.colors.stone,
        radius_size=gr.themes.sizes.radius_lg,
        font=system_sans,
        font_mono=("ui-monospace", "SFMono-Regular", "Menlo", "Consolas", "monospace"),
    ).set(
        button_primary_background_fill="#2e2219",
        button_primary_background_fill_hover="#4a3828",
        button_primary_text_color="#fbf7ee",
        button_primary_background_fill_dark="#d9a441",
        button_primary_background_fill_hover_dark="#e6c46c",
        button_primary_text_color_dark="#17130e",
        input_background_fill="#ffffff",
        input_background_fill_dark="#221c15",
        input_border_color_focus="#d9a441",
        block_background_fill="transparent",
        block_border_width="0px",
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="farm-web",
        description=f"Precision Farm {__version__} -- the grower web app. "
        "Developers: the terminal CLI (farm-cli) is unchanged.",
    )
    p.add_argument("--port", type=int, default=7860)
    p.add_argument(
        "--lan",
        action="store_true",
        help="Listen on every network interface so other laptops on the same Wi-Fi can "
        "open it. Off by default: only this computer can reach the app.",
    )
    p.add_argument("--audit-log", type=Path, default=DEFAULT_AUDIT_LOG)
    p.add_argument("--no-browser", action="store_true", help="Don't open a browser tab.")
    return p.parse_args(argv)


def port_in_use_message(host: str, port: int) -> str | None:
    """None if the app can listen on `port`; otherwise what to do instead.
    Checked before anything starts, so a second copy of the app stops at
    once, with this, instead of a traceback."""
    import socket

    with socket.socket() as s:
        # As the server itself binds: a port with only closed connections
        # left over (just after a restart) is free; a listening one isn't.
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port))
            return None
        except OSError:
            pass
    return (
        f"Port {port} is already in use, so farm-web can't start.\n"
        f"Most likely farm-web is already running: open http://127.0.0.1:{port}, or stop\n"
        "it (Ctrl+C in its terminal) and start it again. To run a second copy:\n"
        f"  uv run --project web farm-web --port {port + 1}"
    )


def started_message(port: int, browser: bool = True) -> str:
    """What the terminal window says once the app is up. Often the window
    the desktop icon opened, so plain words, not Gradio's developer lines."""
    url = f"http://127.0.0.1:{port}"
    first = (
        f"Precision Farm is open in your browser: {url}"
        if browser
        else f"Precision Farm is running. Open {url} in your browser."
    )
    return (
        f"{first}\n"
        "Leave this window open while you use it. Close it (or press Ctrl+C) to stop."
    )


def already_running(port: int) -> bool:
    """Is Precision Farm itself the thing on `port`? (Asks its /config.)"""
    import json
    import urllib.request

    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/config", timeout=3) as r:
            return json.load(r).get("title") == "Precision Farm"
    except Exception:  # noqa: BLE001 -- anything else on the port, or nothing
        return False


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    host = "0.0.0.0" if args.lan else "127.0.0.1"
    if (busy := port_in_use_message(host, args.port)) is not None:
        # Opened twice (say, the desktop icon double-clicked again): show the
        # one that's running instead of an error.
        if already_running(args.port):
            print(f"Precision Farm is already open: http://127.0.0.1:{args.port}")
            if not args.no_browser:
                import webbrowser

                webbrowser.open(f"http://127.0.0.1:{args.port}")
            return 0
        print(busy)
        return 1
    pools = FarmPools(args.audit_log)
    # Load Gemma in the background too, so the first question doesn't wait
    # for it. Best effort: if Ollama is down, the first question says so.
    threading.Thread(target=warm_up, args=(DEFAULT_MODEL,), daemon=True).start()
    setup = make_setup(args.audit_log, pools)
    # Check whether both farms' records are loaded now, in the background,
    # so the page opens straight onto the app (or setup) without waiting.
    setup.prime()

    # Get the example farm (Farm 1A) ready while the page opens: make its
    # records if this is a new computer, then start its MCP servers, so the
    # first question doesn't wait for them (about 7 s once, instead of about
    # 4 s per question). Servers start only once the records exist; any
    # earlier, each would fail to read files that aren't there yet. Farm 1B's
    # start the first time someone picks it.
    threading.Thread(target=setup.start_example_farm, daemon=True).start()
    app = build_app(args.audit_log, pools, setup)
    if args.lan:
        print(
            "LAN mode: anyone on this network can open the app at "
            f"http://<this-computer's-IP>:{args.port} -- use only on a network you trust."
        )
    app.queue(default_concurrency_limit=1).launch(
        prevent_thread_lock=True,
        server_name=host,
        server_port=args.port,
        share=False,
        inbrowser=not args.no_browser,
        footer_links=[],
        head=NEW_SUBJECT_JS + SETUP_HELP_JS + MAP_CLICK_JS + CHECKING_JS + PROOF_JS + COMPARE_JS
        + STORY_JS,
        ssr_mode=False,
        theme=theme(),
        css_paths=[Path(str(files("farm_web") / "static" / "theme.css"))],
        css=EXAMPLE_ICONS_CSS,
        quiet=True,  # Gradio's own lines are for developers; ours follows
    )
    print(started_message(args.port, browser=not args.no_browser))
    add_history_route(app.app, args.audit_log)
    try:
        app.block_thread()  # the first Ctrl+C closes the server
    except KeyboardInterrupt:  # a second one while it closes: just stop
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
