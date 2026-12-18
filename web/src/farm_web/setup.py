"""First-run setup in the browser: everything after `farm-web` starts.

The terminal part is only: install uv, get the code, run farm-web. The page
then walks through the rest, one button at a time, with a progress bar:

    1. Install uv and open this page   (done, or you wouldn't see it)
    2. Install the tools               (uv sync for the generator and six servers; asks first)
    3. Start Ollama                    (detected; started from here if installed)
    4. Download the AI model           (ollama pull, with a bar and the time left)
    5. Get the example farm ready      (by itself, offline: generate, auto-approve
                                        ingest, start its lookup tools)

Before each download, a pre-flight check: enough free space (a hard stop,
with "Check again"), enough memory and an internet connection (warnings).

Then, optionally, "See how messy records are onboarded": Farm 1B's records
are made and farm-ingest's questions about them are asked on the page.

Long jobs run in background threads and the page polls them, so a reload
or a second tab shows the same progress. Nothing here is a new way of
doing a step: Farm 1A uses farm-ingest's own run_ingest, and Farm 1B's
questions go through the same ConfirmationGate (same confirmed-mappings
file, same audit events) as `farm-ingest` in a terminal.
"""

from __future__ import annotations

import dataclasses
import os
import platform
import queue
import re
import shutil
import socket
import subprocess
import threading
import time
from collections.abc import Callable, Iterator
from html import escape
from pathlib import Path

from farm_host.farms import FARMS, REPO_ROOT, Farm
from farm_host.mcp_client import SERVERS

from .setup_help import help_html, help_key

MODEL = "gemma3:4b"
MODEL_SIZE = "about 3.3 GB"
OLLAMA_DOWNLOAD_URL = "https://ollama.com/download"

# Step statuses.
DONE, RUNNING, NEXT, WAITING, FAILED = "done", "running", "next", "waiting", "failed"


# ---------------------------------------------------------------------------
# The outside world, behind one small interface so tests can fake it.


class SetupEnv:
    """What setup touches on this computer. Every method is safe to call
    repeatedly; the slow ones are only ever called from background threads."""

    def __init__(self, audit_log_path: Path):
        self.audit_log_path = audit_log_path
        self._tools_ok = False
        self._tools_checked = float("-inf")

    # Ollama -------------------------------------------------------------
    def ollama_state(self) -> tuple[str, list[str]]:
        """("running", pulled models) | ("installed", []) | ("missing", [])."""
        import ollama

        try:
            models = ollama.Client(timeout=3).list()
            return "running", [m.model for m in models.models]
        except Exception:  # noqa: BLE001 -- any failure to reach it means "not running"
            pass
        if shutil.which("ollama") or _mac_ollama_app():
            return "installed", []
        return "missing", []

    def start_ollama(self) -> None:
        app = _mac_ollama_app()
        if app:
            subprocess.Popen(["open", "-a", str(app)])
            return
        subprocess.Popen(
            [shutil.which("ollama") or "ollama", "serve"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )

    def pull(self, model: str) -> Iterator[tuple[str, int | None, int | None]]:
        """(status, completed bytes, total bytes) as the download goes."""
        import ollama

        for p in ollama.Client().pull(model, stream=True):
            yield p.status or "", p.completed, p.total

    # Pre-flight ---------------------------------------------------------
    def free_bytes(self, key: str) -> int:
        """Free space where that step's download goes: the tools into this
        folder, the model into Ollama's models folder."""
        if key == "model":
            where = Path(os.environ.get("OLLAMA_MODELS") or Path.home() / ".ollama" / "models")
        else:
            where = REPO_ROOT
        while not where.exists() and where != where.parent:
            where = where.parent  # Ollama's folder may not exist yet
        return shutil.disk_usage(where).free

    def memory_bytes(self) -> int | None:
        """This computer's memory (RAM), or None if it can't tell."""
        try:
            if platform.system() == "Windows":
                import ctypes

                class _Status(ctypes.Structure):
                    _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong),
                                ("total", ctypes.c_ulonglong), ("avail", ctypes.c_ulonglong),
                                ("page_total", ctypes.c_ulonglong), ("page_avail", ctypes.c_ulonglong),
                                ("virt_total", ctypes.c_ulonglong), ("virt_avail", ctypes.c_ulonglong),
                                ("ext", ctypes.c_ulonglong)]

                status = _Status(length=ctypes.sizeof(_Status))
                ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
                return int(status.total)
            return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
        except (AttributeError, OSError, ValueError):
            return None

    def online(self, key: str) -> bool:
        """Can this computer reach where that step downloads from?"""
        host = "registry.ollama.ai" if key == "model" else "pypi.org"
        try:
            socket.create_connection((host, 443), timeout=3).close()
            return True
        except OSError:
            return False

    # Tools --------------------------------------------------------------
    def tools_installed(self) -> bool:
        """Every tool's add-ons are installed and match its lock file, so
        nothing after this step needs the internet. Asked of uv offline (a
        tenth of a second for all seven). Once true, remembered; a "no" is
        remembered for a few seconds, since the page asks every second."""
        now = time.monotonic()
        if not self._tools_ok and now - self._tools_checked > 3.0:
            self._tools_ok = all(_in_sync(p) for p in TOOL_PROJECTS)
            self._tools_checked = now
        return self._tools_ok

    def install_tools(self) -> Iterator[tuple[int, int, str]]:
        """Installs each tool's add-ons (the one step that downloads, apart
        from Ollama's model). Yields (done, total, tool name) as it goes."""
        total = len(TOOL_PROJECTS)
        for i, project in enumerate(TOOL_PROJECTS):
            yield i, total, project.name
            done = subprocess.run(
                [_uv(), "sync", "--project", str(project)],
                cwd=REPO_ROOT, capture_output=True, text=True,
            )
            if done.returncode != 0:
                tail = (done.stderr or done.stdout).strip().splitlines()[-2:]
                raise RuntimeError(" ".join(tail) or f"{project.name}: exit code {done.returncode}")
        self._tools_ok = False
        self._tools_checked = float("-inf")  # re-check now
        yield total, total, ""

    # Records ------------------------------------------------------------
    def generate(self, farm: Farm) -> None:
        """Runs the farm's own generate command (the one the docs show),
        offline: the install step already put everything it needs here."""
        args = [_uv(), *farm.generate_cmd.split()[1:]]
        done = subprocess.run(
            args, cwd=REPO_ROOT, capture_output=True, text=True,
            env={**os.environ, "UV_OFFLINE": "1"},
        )
        if done.returncode != 0:
            tail = (done.stderr or done.stdout).strip().splitlines()[-3:]
            raise RuntimeError(" ".join(tail) or f"exit code {done.returncode}")

    def ingest_auto(self, farm: Farm) -> None:
        """farm-ingest --auto-approve-synthetic-only, in this process."""
        from farm_core.audit import AuditLog
        from farm_host.ingest_cli import run_ingest

        run_ingest(
            farm.data_dir,
            farm.confirm_store,
            AuditLog(self.audit_log_path),
            auto_approve_synthetic_only=True,
        )

    def ingest_asking(self, farm: Farm, ask: Callable) -> None:
        """farm-ingest's interactive run, with `ask` in place of the terminal
        prompt. Each approval is saved as soon as it's given."""
        from farm_core import governance
        from farm_core.audit import AuditLog
        from farm_core.pipeline import build_farm_snapshot

        gate = governance.ConfirmationGate(farm.confirm_store, ask, AuditLog(self.audit_log_path))
        build_farm_snapshot(farm.data_dir, confirm_fn=gate)

    def count_unconfirmed(self, farm: Farm) -> int:
        """How many questions an ingest would ask now. Reads only: nothing
        is saved or logged."""
        from farm_core import confirm
        from farm_core.pipeline import build_farm_snapshot

        store = confirm.PersistedConfirm(farm.confirm_store, inner=confirm.refuse_unconfirmed)
        new: set[str] = set()  # one question per key, however often it comes up

        def tally(request):
            if store.has_key(request.key):
                return confirm.ConfirmationResponse(True, store.current_answer(request.key))
            new.add(request.key)
            return confirm.auto_approve(request)

        build_farm_snapshot(farm.data_dir, confirm_fn=tally)
        return len(new)

    def has_data(self, farm: Farm) -> bool:
        return any((farm.data_dir / "boundaries").glob("*.geojson"))

    def is_loaded(self, farm: Farm) -> bool:
        """True when every question this farm's records raise is answered:
        exactly what the MCP servers need. Cached on the files it reads."""
        if not (self.has_data(farm) and farm.confirm_store.is_file()):
            return False
        stamp = (
            farm.key,
            farm.confirm_store.stat().st_mtime_ns,
            (farm.data_dir / "boundaries").stat().st_mtime_ns,
        )
        with _LOADED_LOCKS.setdefault(farm.key, threading.Lock()):
            if stamp not in _LOADED:
                _LOADED[stamp] = self.count_unconfirmed(farm) == 0
            return _LOADED[stamp]


# One lock per farm, so both farms are checked at the same time.
_LOADED: dict[tuple, bool] = {}
_LOADED_LOCKS: dict[str, threading.Lock] = {k: threading.Lock() for k in FARMS}


# What "Install the tools" installs: the example-records generator and the
# six lookup tools (MCP servers), each its own uv project. The web app's own
# add-ons are already there: `uv run --project web farm-web` installed them.
TOOL_PROJECTS: tuple[Path, ...] = (
    REPO_ROOT / "generator",
    *(REPO_ROOT / "servers" / dir_name for dir_name, _ in SERVERS.values()),
)


def _uv() -> str:
    return os.environ.get("UV") or shutil.which("uv") or "uv"


def _in_sync(project: Path) -> bool:
    try:
        done = subprocess.run(
            [_uv(), "sync", "--project", str(project), "--dry-run", "--offline"],
            cwd=REPO_ROOT, capture_output=True, text=True, timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.returncode == 0 and "Would make no changes" in (done.stderr + done.stdout)


def _mac_ollama_app() -> Path | None:
    if platform.system() != "Darwin":
        return None
    for root in (Path("/Applications"), Path.home() / "Applications"):
        if (root / "Ollama.app").is_dir():
            return root / "Ollama.app"
    return None


# ---------------------------------------------------------------------------
# Background jobs and the Farm 1B questions.


@dataclasses.dataclass
class Job:
    state: str = "idle"  # idle | running | done | failed
    message: str = ""
    fraction: float | None = None
    started: float = 0.0

    @property
    def running(self) -> bool:
        return self.state == "running"

    def elapsed(self) -> str:
        return f"{time.monotonic() - self.started:.0f} s"


@dataclasses.dataclass(frozen=True)
class Question:
    number: int
    total: int
    kind: str
    title: str  # what is being asked, in plain words
    proposal: str  # the tool's guess, in plain words
    warning: str  # non-empty when the tool itself can't tell
    choices: tuple[str, ...]  # other fields it could be (name questions only)


class Questions:
    """farm-ingest's questions for one farm, asked one at a time on the page.

    The ingest runs in a background thread; when it needs an answer it waits
    here until the page gives one. Saying no (with no other field picked)
    stops the ingest, like in the terminal: nothing is guessed, and what was
    already approved stays approved."""

    def __init__(self, env: SetupEnv, farm: Farm, on_done: Callable[[], None] | None = None):
        self.env, self.farm = env, farm
        self.on_done = on_done or (lambda: None)
        self.state = "idle"  # idle | reading | asking | done | stopped | failed
        self.message = ""
        self.request = None
        self.asked = 0
        self.total = 0  # 0 until counted
        self.pending = False  # an answer was given; the next question isn't here yet
        self._answers: queue.Queue = queue.Queue()
        self._changed = threading.Condition()

    def _set(self, **kw) -> None:
        with self._changed:
            for k, v in kw.items():
                setattr(self, k, v)
            self._changed.notify_all()

    def start(self) -> None:
        if self.state in ("reading", "asking"):
            return
        self._set(state="reading", message="", request=None, asked=0, total=0, pending=False)
        # The count is only for "Question 3 of 14": worked out alongside,
        # so the first question doesn't wait for it.
        threading.Thread(target=self._count, name="farm-setup-count", daemon=True).start()
        threading.Thread(target=self._run, name="farm-setup-questions", daemon=True).start()

    def _count(self) -> None:
        try:
            total = self.env.count_unconfirmed(self.farm)
        except Exception:  # noqa: BLE001 -- the run itself reports any problem
            return
        self._set(total=total)

    def _run(self) -> None:
        from farm_core.confirm import ConfirmationRejected

        try:
            self.env.ingest_asking(self.farm, self._ask)
        except ConfirmationRejected as e:
            self._set(state="stopped", request=None, pending=False, message=str(e))
            return
        except Exception as e:  # noqa: BLE001 -- shown on the page, not a crash
            self._set(state="failed", request=None, pending=False, message=str(e))
            return
        self._set(state="done", request=None, pending=False)
        self.on_done()

    def _ask(self, request):
        self._set(state="asking", request=request, asked=self.asked + 1, pending=False)
        return self._answers.get()

    def answer(self, response, wait: float = 2.0) -> None:
        """Hand the page's answer to the ingest, then wait briefly for the
        next question so the page can show it straight away. If it takes
        longer, the page says so and picks it up on its next refresh."""
        from farm_core.confirm import ConfirmationResponse

        assert isinstance(response, ConfirmationResponse)
        with self._changed:
            current = self.request
            if current is None or self.pending:
                return
            self.pending = True
            self._answers.put(response)
            self._changed.wait_for(lambda: self.request is not current, timeout=wait)

    def approve(self) -> None:
        from farm_core.confirm import ConfirmationResponse

        if self.request is not None:
            self.answer(ConfirmationResponse(approved=True, answer=self.request.proposal))

    def pick(self, field: str) -> None:
        from farm_core.confirm import ConfirmationResponse

        if self.request is not None and field:
            self.answer(ConfirmationResponse(approved=True, answer={"canonical_boundary_name": field}))

    def refuse(self) -> None:
        from farm_core.confirm import ConfirmationResponse

        if self.request is not None:
            self.answer(ConfirmationResponse(approved=False, answer={}))

    def question(self) -> Question | None:
        r = self.request
        if r is None or self.state != "asking" or self.pending:
            return None
        return describe(r, self.asked, self.total if self.total >= self.asked else 0)


def describe(request, number: int, total: int) -> Question:
    """A confirmation request in plain words."""
    p, ctx = request.proposal, request.context
    if request.kind == "naming_drift_alias":
        target = p.get("canonical_boundary_name", "?")
        candidates = list(
            dict.fromkeys([*(ctx.get("acreage_candidates") or []), *(ctx.get("string_candidates") or [])])
        )
        m = re.match(r"(.+?) name '(.+)' in season (\d+)", request.subject)
        subject = (
            f"'{m[2]}' in the {m[3]} {m[1].lower()}" if m else request.subject.split(" has ")[0]
        )
        warning = ""
        if len(ctx.get("acreage_candidates") or []) > 1:
            warning = (
                f"{len(ctx['acreage_candidates'])} fields are this size that year, "
                "so the acres can't tell them apart. Check this one."
            )
        return Question(
            number, total, request.kind,
            title=f"{subject}: which field is it?",
            proposal=target,
            warning=warning,
            choices=tuple(c for c in candidates if c != target),
        )
    if request.kind == "column_mapping":
        basis = {"total_dollars": "total dollars for the field", "per_acre": "dollars per acre"}.get(
            p.get("cost_basis", ""), str(p.get("cost_basis"))
        )
        m = re.search(r"season (\d+)", request.subject)
        where = f"The {m[1]} cost ledger" if m else request.subject.split(" (header")[0]
        return Question(
            number, total, request.kind,
            title=f"{where}: are the costs in {basis}?",
            proposal=f"Costs in {basis}",
            warning="",
            choices=(),
        )
    if request.kind == "identity_event":
        kind = p.get("type")
        if kind == "split":
            change = f"{p['parent_name']} was split into {' and '.join(p['child_names'])}"
        elif kind == "merge":
            change = f"{' and '.join(p['parent_names'])} were merged into {p['child_name']}"
        elif kind == "rename":
            change = f"{p['old_name']} was renamed {p['new_name']}"
        elif kind == "rental_lost":
            change = f"{p['field_name']} stopped being farmed after {p['last_season_present']}"
        else:
            change = request.subject
        when = request.subject.split(":")[0].split(" between ")[-1]
        return Question(
            number, total, request.kind,
            title=f"Between {when.replace('season ', '')}: {change}?",
            proposal=change,
            warning="",
            choices=(),
        )
    return Question(number, total, request.kind, request.subject, str(p), "", ())


# ---------------------------------------------------------------------------
# The steps.


@dataclasses.dataclass(frozen=True)
class Step:
    key: str
    title: str
    status: str  # done | running | next | waiting | failed
    detail: str = ""  # one line under the title; may hold a link (HTML)
    action: str = ""  # the button's label when this step is next
    fraction: float | None = None  # a progress bar, while running
    warning: str = ""  # a ⚠ line from the pre-flight check


class Setup:
    """The whole first-run checklist, its background jobs, and what the
    one button on the page does next."""

    def __init__(self, env: SetupEnv, start_farm: Callable[[str], None] | None = None):
        """`start_farm(key)` (re)starts that farm's lookup tools and waits
        until they're ready."""
        self.env = env
        self.start_farm = start_farm or (lambda key: None)
        self.jobs = {k: Job() for k in ("tools", "ollama", "model", "farm1a", "farm1b", "johnson")}
        # Once Farm 1B's questions are all answered, its tools start in the
        # background, so the first Farm 1B question doesn't wait for them.
        self.questions = Questions(
            env, FARMS["farm1b"],
            on_done=lambda: threading.Thread(
                target=self.start_farm, args=("farm1b",), daemon=True
            ).start(),
        )
        self._lock = threading.Lock()
        self._clock = time.monotonic
        # Pre-flight results per download step: (when checked, Preflight).
        self._checks: dict[str, tuple[float, Preflight]] = {}
        self._checking: set[str] = set()

    # -- pre-flight ---------------------------------------------------------
    def check(self, key: str) -> Preflight:
        """Measures now (up to 3 s, for the internet check). Used when the
        farmer clicks, so a download never starts on a stale answer."""
        env = self.env
        need = NEEDS_FREE[key]
        free = env.free_bytes(key)
        blocker = warning = ""
        if free < need:
            blocker = (
                f"This computer has {_gb(free)} GB of free space; this needs about "
                f"{_gb(need)} GB. Make room (empty the Trash or Recycle Bin, delete old "
                "downloads), then click Check again."
            )
        if key == "model":
            memory = env.memory_bytes()
            if memory is not None and memory < MODEL_MEMORY:
                warning = (
                    f"This computer has {memory / 2**30:.0f} GB of memory; the AI model works "
                    f"best with {MODEL_MEMORY // 2**30} GB or more. It will still work, but "
                    "answers may be slow."
                )
        online = env.online(key)
        if not online and not blocker:
            warning = (
                "This computer doesn't seem to be connected to the internet. Connect it "
                "(Wi-Fi or cable) before you start." + (f" {warning}" if warning else "")
            )
        result = Preflight(blocker=blocker, warning=warning, online=online)
        self._checks[key] = (self._clock(), result)
        return result

    def preflight(self, key: str) -> Preflight:
        """The last check, for drawing the page without waiting. Re-checked in
        the background when it's more than 10 s old; until the first check
        is back, nothing is shown."""
        checked, result = self._checks.get(key, (float("-inf"), Preflight()))
        if self._clock() - checked > 10 and key not in self._checking:
            self._checking.add(key)

            def refresh():
                try:
                    self.check(key)
                except Exception:  # noqa: BLE001 -- a check that can't run shows nothing
                    pass
                finally:
                    self._checking.discard(key)

            threading.Thread(target=refresh, daemon=True).start()
        return result

    def _with_preflight(self, step: Step) -> Step:
        """A download step that's next (or failed): add what the pre-flight
        check found. Too little space stops it, with Check again."""
        if step.status not in (NEXT, FAILED):
            return step
        pre = self.preflight(step.key)
        if pre.blocker:
            return dataclasses.replace(
                step, status=NEXT, detail=pre.blocker, action="Check again", warning=pre.warning
            )
        if step.status == FAILED and not pre.online:
            return dataclasses.replace(
                step, detail="It stopped because this computer isn't connected to the "
                "internet. Connect it (Wi-Fi or cable), then click Try again.",
            )
        return dataclasses.replace(step, warning=pre.warning)

    # -- reading the state ------------------------------------------------
    def steps(self) -> list[Step]:
        ollama_state, pulled = self.env.ollama_state()
        jobs = self.jobs
        f1 = FARMS["farm1a"]
        steps = [Step("uv", "Install uv and open this page", DONE, "Done in the terminal.")]

        # Tools: the one download besides the model, so it asks first.
        tools = jobs["tools"]
        tools_ok = self.env.tools_installed()
        title = "Install the tools"
        if tools_ok:
            steps.append(Step("tools", title, DONE, "Installed."))
        elif tools.running:
            steps.append(Step("tools", title, RUNNING, tools.message, fraction=tools.fraction))
        elif tools.state == "failed":
            steps.append(self._with_preflight(
                Step("tools", title, FAILED, tools.message, action="Try again")
            ))
        else:
            steps.append(self._with_preflight(Step(
                "tools", title, NEXT,
                "Downloads the add-ons Precision Farm needs to make the example farm and look "
                "things up in records. Needs the internet, once; about a minute.",
                action="Install the tools",
            )))

        # Ollama
        if ollama_state == "running":
            steps.append(Step("ollama", "Start Ollama", DONE, "Running."))
        elif not tools_ok:
            title = "Start Ollama" if ollama_state == "installed" else "Install Ollama"
            steps.append(Step("ollama", title, WAITING, "After the tools are installed."))
        elif jobs["ollama"].running:
            steps.append(Step("ollama", "Start Ollama", RUNNING, f"Starting... {jobs['ollama'].elapsed()}"))
        elif ollama_state == "installed":
            failed = jobs["ollama"].state == "failed"
            steps.append(Step(
                "ollama", "Start Ollama", FAILED if failed else NEXT,
                jobs["ollama"].message if failed else "Installed, not running yet.",
                action="Start Ollama",
            ))
        else:
            steps.append(Step(
                "ollama", "Install Ollama", NEXT,
                f'Runs the AI model on this computer. <a href="{OLLAMA_DOWNLOAD_URL}" '
                'target="_blank" rel="noopener">Download Ollama</a>, install it, then come back.',
                action="I've installed Ollama",
            ))

        # Model
        model = jobs["model"]
        if MODEL in pulled:
            steps.append(Step("model", "Download the AI model", DONE, f"{MODEL} is ready."))
        elif model.running:
            steps.append(Step("model", "Download the AI model", RUNNING, model.message, fraction=model.fraction))
        elif ollama_state != "running":
            steps.append(Step("model", "Download the AI model", WAITING, "Needs Ollama running first."))
        else:
            failed = model.state == "failed"
            steps.append(self._with_preflight(Step(
                "model", "Download the AI model", FAILED if failed else NEXT,
                model.message if failed else f"{MODEL}, {MODEL_SIZE}, one time.",
                action=f"Download {MODEL} ({MODEL_SIZE.removeprefix('about ')})",
            )))

        # The example farm: made, loaded and its lookup tools started by
        # itself as soon as the app opens. Shown only so its progress (or a
        # problem) is visible; nothing to click unless it fails.
        farm = jobs["farm1a"]
        title = "Get the example farm ready"
        if farm.running:
            steps.append(Step("farm1a", title, RUNNING, f"{farm.message} {farm.elapsed()}"))
        elif farm.state == "failed":
            steps.append(Step("farm1a", title, FAILED, farm.message, action="Try again"))
        elif self.env.is_loaded(f1) and tools_ok:
            steps.append(Step("farm1a", title, DONE, "Ready."))
        elif not tools_ok:
            steps.append(Step(
                "farm1a", title, WAITING, "Starts by itself once the tools are installed."
            ))
        else:
            steps.append(Step("farm1a", title, NEXT, "Starts by itself in a moment."))
        return _mark_next(steps)

    def messy_steps(self) -> list[Step]:
        """The optional part: Farm 1B's messy records, and the questions the
        tool asks about them before it will answer anything."""
        f2 = FARMS["farm1b"]
        return _mark_next([
            self._farm_step(
                "farm1b", "Make Farm 1B's messy records", f2,
                ready=lambda: self.env.has_data(f2),
                hint="The same farm, with the mistakes real records have. A few seconds.",
                action="Make Farm 1B's records",
            ),
            self._questions_step(f2),
        ])

    def _farm_step(self, key, title, farm, ready, hint, action) -> Step:
        job = self.jobs[key]
        if job.running:
            return Step(key, title, RUNNING, f"{job.message} {job.elapsed()}")
        if ready():
            return Step(key, title, DONE, "Ready." if key == "farm1a" else "Made.")
        if job.state == "failed":
            return Step(key, title, FAILED, job.message, action="Try again")
        return Step(key, title, NEXT, hint, action=action)

    def _questions_step(self, farm: Farm) -> Step:
        title = "Check how to read Farm 1B's records"
        q = self.questions
        if q.state == "reading":
            return Step("questions", title, RUNNING, "Reading Farm 1B's records...")
        if q.state == "asking":
            of = f" of {q.total}" if q.total >= q.asked else ""
            return Step(
                "questions", title, RUNNING,
                "Checking your answer..." if q.pending
                else f"Question {q.asked}{of}. Answer it below.",
                fraction=(q.asked - 1) / q.total if q.total >= q.asked else None,
            )
        if not self.env.has_data(farm):
            return Step("questions", title, WAITING, "Needs Farm 1B's records first.")
        if self.env.is_loaded(farm):
            return Step("questions", title, DONE, "All answered.")
        if q.state == "stopped":
            return Step(
                "questions", title, FAILED,
                "Stopped at a question you said no to, so nothing was guessed. "
                "Your other answers are saved. Start again to answer it.",
                action="Start again",
            )
        if q.state == "failed":
            return Step("questions", title, FAILED, q.message, action="Try again")
        return Step(
            "questions", title, NEXT,
            "Before it answers anything, the tool asks about what it can't be sure of. "
            "14 quick questions; one guess is wrong on purpose.",
            action="Start the questions",
        )

    def is_complete(self, steps: list[Step] | None = None) -> bool:
        return all(s.status == DONE for s in (steps or self.steps()))

    def prime(self) -> None:
        """Check both farms' records in the background (a few seconds each,
        side by side), so the first page load doesn't wait for them."""
        for farm in FARMS.values():
            threading.Thread(target=self.env.is_loaded, args=(farm,), daemon=True).start()

    def records_ready(self) -> bool:
        """Setup is done: the app itself can open."""
        return self.is_complete()

    def messy_ready(self) -> bool:
        """Farm 1B's records are made and every question about them answered."""
        return self.env.is_loaded(FARMS["farm1b"])

    def johnson_ready(self) -> bool:
        """Farm 2 (Johnson Farm) is made and loaded. It has no setup step of
        its own: it is made by itself, in the background, after Farm 1A."""
        return self.env.is_loaded(FARMS["johnson"])

    @property
    def busy(self) -> bool:
        # Johnson Farm is made quietly in the background: never "busy".
        return any(j.running for k, j in self.jobs.items() if k != "johnson") or self.questions.state in (
            "reading", "asking"
        )

    # -- doing the next thing ---------------------------------------------
    def do_next(self, messy: bool = False) -> None:
        """What the page's one button does: the first step marked next."""
        steps = self.messy_steps() if messy else self.steps()
        nxt = next((s for s in steps if s.status in (NEXT, FAILED) and s.action), None)
        if nxt is not None:
            self.do(nxt.key)

    def do(self, key: str) -> None:
        with self._lock:
            if key == "questions":
                self.questions.start()
                return
            job = self.jobs.get(key)
            if job is None or job.running:
                return
            if key in NEEDS_FREE:
                # A click on "Check again" only re-checks: the download
                # itself still waits for its own button.
                was_blocked = bool(self._checks.get(key, (0, Preflight()))[1].blocker)
                if self.check(key).blocker or was_blocked:
                    return
            target = {
                "ollama": self._start_ollama,
                "model": self._pull_model,
                "farm1a": self._make_farm1a,
                "farm1b": self._make_farm1b,
                "johnson": self._make_johnson,
                "tools": self._install_tools,
            }[key]
            job.state, job.message, job.fraction, job.started = "running", "Starting...", None, time.monotonic()
        threading.Thread(target=self._run_job, args=(key, target), daemon=True).start()

    def start_example_farm(self) -> None:
        """Called when the app opens, in the background: makes the example
        farm (Farm 1A) if it isn't there yet, and starts its lookup tools
        either way, so nobody has to wait for them or click anything."""
        if not self.env.tools_installed():
            return  # the install step starts it, once the tools are there
        if not self.env.is_loaded(FARMS["farm1a"]):
            self.do("farm1a")
            return
        self.make_johnson()
        try:
            self.start_farm("farm1a")
        except Exception:  # noqa: BLE001 -- the first question retries and reports it
            pass

    def make_johnson(self) -> None:
        """Makes Farm 2 (Johnson Farm) in the background if it isn't there:
        clean records, so nothing to ask. Its servers start on first pick."""
        if self.env.tools_installed() and not self.env.is_loaded(FARMS["johnson"]):
            self.do("johnson")

    def auto_continue(self) -> None:
        """Makes the example farm if it's missing and nothing is making it
        (say, its records were deleted while the app was open)."""
        if (
            self.jobs["farm1a"].state == "idle"
            and self.env.tools_installed()
            and not self.env.is_loaded(FARMS["farm1a"])
        ):
            self.do("farm1a")

    def _run_job(self, key: str, target: Callable[[Job], None]) -> None:
        job = self.jobs[key]
        try:
            target(job)
        except Exception as e:  # noqa: BLE001 -- shown on the page, not a crash
            job.state, job.message = "failed", f"Didn't work: {e}"
            return
        job.state, job.message, job.fraction = "done", "", None

    def _start_ollama(self, job: Job) -> None:
        state, _ = self.env.ollama_state()
        if state == "missing":
            raise RuntimeError("Ollama isn't installed yet. Install it, then try again.")
        if state == "installed":
            self.env.start_ollama()
        for _ in range(60):  # it usually answers within a few seconds
            if self.env.ollama_state()[0] == "running":
                return
            time.sleep(0.5)
        raise RuntimeError("Ollama didn't start within 30 seconds. Open the Ollama app, then try again.")

    def _pull_model(self, job: Job) -> None:
        job.message = "Connecting..."
        speed = Speed(self._clock)
        for status, done, total in self.env.pull(MODEL):
            if total:
                done = done or 0
                job.fraction = done / total
                left = time_left(total - done, speed.add(total, done))
                job.message = f"Downloading: {_gb(done)} of {_gb(total)} GB" + (
                    f" · {left}" if left else ""
                )
            else:
                job.message = status.capitalize() + "..."

    def _make_farm1a(self, job: Job) -> None:
        farm = FARMS["farm1a"]
        job.message = "Writing ten seasons of example records..."
        self.env.generate(farm)
        job.message = "Loading them..."
        self.env.ingest_auto(farm)
        job.message = "Starting the lookup tools (the first time takes about a minute)..."
        self.start_farm("farm1a")
        self.make_johnson()

    def _make_johnson(self, job: Job) -> None:
        farm = FARMS["johnson"]
        job.message = "Writing Johnson Farm's eight seasons of records..."
        self.env.generate(farm)
        job.message = "Loading them..."
        self.env.ingest_auto(farm)

    def _install_tools(self, job: Job) -> None:
        for done, total, name in self.env.install_tools():
            job.fraction = done / total
            job.message = (
                f"Installing {done + 1} of {total}... {job.elapsed()}" if name else "Checking..."
            )
        if not self.env.tools_installed():
            raise RuntimeError("Something is still missing. Check the internet connection.")
        # The example farm needs nothing else: start it now, in the background.
        threading.Thread(target=self.start_example_farm, daemon=True).start()

    def _make_farm1b(self, job: Job) -> None:
        job.message = "Writing ten seasons of records..."
        self.env.generate(FARMS["farm1b"])



def _gb(n: int) -> str:
    return f"{n / 1e9:.1f}"


# Free space each download needs: the model (3.3 GB) with room to unpack,
# and the tools (about 0.5 GB of add-ons) with some to spare.
NEEDS_FREE = {"tools": 1_000_000_000, "model": 4_000_000_000}
# Below this much memory, gemma3:4b still runs, but slowly.
MODEL_MEMORY = 8 * 2**30


@dataclasses.dataclass(frozen=True)
class Preflight:
    blocker: str = ""  # stops the step until fixed
    warning: str = ""  # shown, doesn't stop it
    online: bool = True


class Speed:
    """Download speed over the last 15 seconds, so the time left follows
    the connection as it speeds up or slows down. Starts again when a new
    part of the download (a new total) begins."""

    WINDOW = 15.0

    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self._clock = clock
        self._total: int | None = None
        self._samples: list[tuple[float, int]] = []

    def add(self, total: int, done: int) -> float | None:
        """Bytes per second, or None until there's 3 seconds to go on."""
        now = self._clock()
        if total != self._total:
            self._total, self._samples = total, []
        self._samples.append((now, done))
        while now - self._samples[0][0] > self.WINDOW:
            self._samples.pop(0)
        t0, d0 = self._samples[0]
        if now - t0 < 3 or done <= d0:
            return None
        return (done - d0) / (now - t0)


def time_left(remaining: int, speed: float | None) -> str:
    """'about 12 minutes left', in words a farmer reads at a glance."""
    if not speed:
        return ""
    seconds = remaining / speed
    if seconds < 60:
        return "less than a minute left"
    minutes = round(seconds / 60)
    if minutes < 60:
        return f"about {minutes} minute{'s' if minutes != 1 else ''} left"
    hours, minutes = divmod(minutes, 60)
    minutes = round(minutes / 10) * 10  # "about 1 hour 20 minutes": no false precision
    if minutes == 60:
        hours, minutes = hours + 1, 0
    text = f"about {hours} hour{'s' if hours != 1 else ''}"
    return text + (f" {minutes} minutes left" if minutes else " left")


def _mark_next(steps: list[Step]) -> list[Step]:
    """Only the first actionable step keeps NEXT; later ones wait their turn
    (shown, with their reason, but no button)."""
    seen = False
    out = []
    for s in steps:
        if s.status == NEXT:
            if seen:
                s = dataclasses.replace(s, status=WAITING)
            seen = True
        out.append(s)
    return out


# ---------------------------------------------------------------------------
# The page.

_ICONS = {DONE: "✓", RUNNING: "", NEXT: "→", WAITING: "", FAILED: "!"}


SETUP_TEXT = {
    "todo": "Set up Precision Farm",
    "done": "Setup complete",
    "done_sub": "Farm 1A's records are ready to ask about. They stay on this computer.",
    "intro": "",
}
MESSY_TEXT = {
    "todo": "Onboarding messy records",
    "done": "Farm 1B is ready",
    "done_sub": "Ask it the same questions as Farm 1A: its checks catch the mistakes. "
    "Switch farms any time with the Farm 1A / Farm 1B switch at the top.",
    "intro": "Real records are messy: a field spelled five ways, a field split in two, "
    "a spreadsheet in the wrong units. Farm 1B is the same farm as Farm 1A with those "
    "mistakes on purpose. Before answering anything, the tool asks you about each "
    "one, once, instead of guessing.",
}


def progress_html(steps: list[Step], text: dict[str, str] = SETUP_TEXT) -> str:
    done = sum(s.status == DONE for s in steps)
    total = len(steps)
    if done == total:
        heading = text["done"]
        sub = escape(text["done_sub"])
    else:
        current = next((s for s in steps if s.status in (RUNNING, NEXT, FAILED)), steps[done])
        heading = text["todo"]
        sub = f"{done} of {total} done. Now: {escape(current.title)}."
    intro = f'<p class="pf-setup-intro">{escape(text["intro"])}</p>' if text["intro"] else ""
    current = next((s.key for s in steps if s.status in (RUNNING, NEXT, FAILED)), None)
    rows = "".join(_step_row(i, s, s.key == current) for i, s in enumerate(steps, 1))
    return (
        '<div class="pf-setup">'
        f'<p class="pf-setup-h">{heading}</p>'
        f"{intro}"
        f'<p class="pf-muted pf-setup-sub">{sub}</p>'
        f'<div class="pf-setup-bar" role="progressbar" aria-valuemin="0" aria-valuemax="{total}" '
        f'aria-valuenow="{done}"><span style="width:{100 * done / total:.0f}%"></span></div>'
        f'<ol class="pf-steps">{rows}</ol></div>'
    )


def _step_row(n: int, s: Step, current: bool = False) -> str:
    icon = "" if s.status == RUNNING else (_ICONS[s.status] or str(n))  # running: a spinner
    bar = ""
    if s.status == RUNNING:
        if s.fraction is not None:
            bar = f'<div class="pf-step-bar"><span style="width:{100 * s.fraction:.0f}%"></span></div>'
        else:
            bar = '<div class="pf-step-bar pf-step-bar-busy"><span></span></div>'
    detail = s.detail if "<a " in s.detail else escape(s.detail)
    if s.status == DONE:
        detail = ""  # done is done: one line each, so the current step stays in view
    # Step-by-step help, opened for the current step. A done step needs none,
    # except the first: how to open the app again next time.
    help_ = "" if s.status == DONE and s.key != "uv" else help_html(help_key(s.key, s.title), current)
    return (
        f'<li class="pf-step pf-step-{s.status}">'
        f'<span class="pf-step-icon">{icon}</span>'
        f'<div class="pf-step-body"><span class="pf-step-title">{escape(s.title)}</span>'
        + (f'<span class="pf-step-detail">{detail}</span>' if detail else "")
        + (f'<span class="pf-step-warn">⚠ {escape(s.warning)}</span>' if s.warning else "")
        + f"{bar}{help_}</div></li>"
    )


def question_html(q: Question) -> str:
    warning = f'<p class="pf-q-warn">⚠ {escape(q.warning)}</p>' if q.warning else ""
    return (
        '<div class="pf-question-card">'
        f'<p class="pf-eyebrow">Question {q.number}{f" of {q.total}" if q.total else ""}</p>'
        f'<p class="pf-q-title">{escape(q.title)}</p>'
        f'<p class="pf-q-proposal">Best guess from the records: <strong>{escape(q.proposal)}</strong></p>'
        f"{warning}</div>"
    )
