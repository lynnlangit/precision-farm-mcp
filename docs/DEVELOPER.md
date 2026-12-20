# Developer notes

For the overview and quick start, see the [README](../README.md). How the
pieces fit together is in [ARCHITECTURE.md](ARCHITECTURE.md), and how it is
tested is in [VERIFICATION.md](VERIFICATION.md).

## Quick start notes

- Every query refuses until `farm-ingest` has run for that farm: MCP servers
  can't ask a human, so each name, field change and column mapping is
  confirmed once up front. `--auto-approve-synthetic-only` is allowed only
  for the example data, whose answers are already known: one of the example
  farms' folders, holding exactly the files listed in the generator's
  `generated_files.json`, unchanged. A grower's own records in
  `data/synthetic/` fail that check, so they are always confirmed by a person.
  If example data fails it (an older checkout, say), delete the folder and
  generate it again.
- Regenerating Farm 1B's data also rewrites [EVAL_QUESTIONS.md](EVAL_QUESTIONS.md).
  Restart `farm-web` afterwards, because it keeps its servers running
  between questions.
- `farm-web --lan` shares the app on the local Wi-Fi. It is local only
  otherwise.

## Setup from the terminal

`farm-web` walks a new computer through setup in the browser
(`farm_web/setup.py`). Its **Add a desktop icon** button (`farm_web/launcher.py`)
writes a file that runs `uv run --project web farm-web` in this folder with uv's
full path: `~/Desktop/Precision Farm.command` on Mac, `Precision Farm.bat` on the
Windows desktop, and `~/.local/share/applications/precision-farm.desktop` (plus a
copy on the desktop) on Linux. On a Mac it also gets the Precision Farm picture
(`static/icon.png`, drawn by `scripts/make_icon.py`, set with `osascript`). The
main page offers the same button when there's no icon, or **Update the desktop
icon** when the file differs from today's `launcher.script()`. `farm-web` starts
Gradio with `quiet=True` and prints one plain line instead (`started_message`).
The same steps, by hand:

```bash
# Every project's add-ons (the web app's are already there); after this,
# nothing but `ollama pull` needs the internet
uv sync --project generator
for s in servers/mcp-*; do uv sync --project "$s"; done

ollama pull gemma3:4b

# Farm 1B (messy records): generate, then confirm each name and mapping once
uv run --project generator python -m farm_data_gen.cli --seed 42 --out data/synthetic
uv run --project host farm-ingest

# Farm 1A (clean records): generate and auto-approve (example data only)
uv run --project generator python -m farm_data_gen.cli --seed 42 --clean --out data/synthetic-clean
uv run --project host farm-ingest --auto-approve-synthetic-only \
  --data-dir data/synthetic-clean --confirm-store data/confirmed_mappings_clean.json

# Farm 2 (Johnson Farm, a different farm, clean records): same as Farm 1A
uv run --project generator python -m farm_data_gen.cli --farm johnson --out data/johnson
uv run --project host farm-ingest --auto-approve-synthetic-only \
  --data-dir data/johnson --confirm-store data/confirmed_mappings_johnson.json

uv run --project host farm-preflight   # checks everything above
```

The setup page uses the same code: the generator's own command, farm-ingest's
`run_ingest` for Farm 1A, and farm-ingest's `ConfirmationGate` for Farm 1B's
questions, so the confirmed-mappings file and the audit events are the same
either way. "Install the tools" runs `uv sync` for the generator and the six
servers (it's done when `uv sync --dry-run --offline` says "Would make no
changes" for each); everything after it runs with `UV_OFFLINE=1`. Once the
tools are installed, `farm-web` makes Farm 1A by itself (generate,
auto-approve ingest, then start its servers), then Farm 2 the same way
(its servers start on its first pick), so setup proper is the
tools, Ollama, the model and waiting for Farm 1A; it shows until Farm 1A's records
are fully confirmed (every question a fresh ingest would ask is answered).
Farm 1B is the optional "See how messy records are onboarded" walk-through,
offered when setup finishes and beside Farm 1A in the top bar's farm switch
until Farm 1B is confirmed; the switch lists Farm 1B only after that.

To go through setup again, stop `farm-web` and run `scripts/reset_setup.sh`:
it deletes every example farm's generated records and saved answers (`-y` skips the
prompt, `--audit` also deletes the question log, `--tools` also deletes the
installed tools so "Install the tools" runs again). Ollama and the model are
left alone; quit Ollama to see the "Start Ollama" step.

## farm-cli

`farm-cli` is the developers' interface. It answers through the same code
as the web app and adds a model-free `--intent` path that prints the raw
JSON result (`farm-cli --list-intents`).

```bash
uv run --project host farm-cli "was the north eighty a bad field or a bad year"
uv run --project host farm-cli --version
```

![farm-cli answering "was the north eighty a bad field or a bad year" on a Mac](images/farm-cli-example.png)

## Commands and settings

| Command | What it does |
|---|---|
| `farm-ingest` | Confirms names, field changes and column mappings once, with a human present |
| `farm-preflight` | Checks uv, Ollama, the model, the data and ingest, then runs a live query |
| `farm-web` | The grower web app (`--port`, `--lan`, `--no-browser`). If it's already running on that port, it opens the browser on it and exits |
| `farm-cli` | One question in the terminal; `--intent` skips the model; `--model phi4-mini` uses another Ollama model (developers only, see [MODELS.md](MODELS.md)) |
| `farm-evals` | Grades the 16 eval questions (plus 5 on Farm 1A and 12 on Farm 2) against the answer key for each `--models` you list, side by side ([MODELS.md](MODELS.md)) |
| `farm-metrics` | Governance report from the audit log (`--out` writes it to a file) |
| `scripts/reset_setup.sh` | Deletes the example farms' records and saved answers, so `farm-web` opens on setup again (`-y`, `--audit`, `--tools`) |
| `scripts/probe_narration.py` | Asks questions through the real model and prints what each check did |
| `scripts/run_evals.py` | Asks every [eval question](EVAL_QUESTIONS.md) through the real model and writes `data/eval_results.md`: expected answer, tool called and actual answer side by side (`1 7 F2` runs just those; `--farm farm1a`; `--model`; `--out`) |

The MCP servers read these settings from the environment. The web app
sets the first two per farm, and `farm-cli --audit-log` sets the third.

| Setting | Default |
|---|---|
| `FARM_DATA_DIR` | `data/synthetic` (Farm 1B) |
| `FARM_CONFIRM_STORE` | `data/confirmed_mappings.json` |
| `FARM_AUDIT_LOG` | `data/audit.jsonl` |
| `FARM_SERVER_START_TIMEOUT` | 120 seconds (the first start builds each server's environment) |

## The web demo

A copy of the app runs on GitHub Pages, served from `docs/` on the
`static-site` branch (the built site is never on `main`). After a change
worth showing, rebuild and publish it from your computer, no Ollama needed:
`scripts/demo_site/make.py --publish --push`. If the change alters what
Gemma is asked, the build lists the questions to record with `--record`
(Ollama running); commit `demo/gemma-replies.jsonl`. Details in
[demo/README.md](../demo/README.md).

## Repository layout

| Path | What it is |
|---|---|
| `generator/` | Synthetic-data generator: Farm 1A/1B by default (10 seasons, 12 fields) or another farm's profile (`--farm johnson`: 8 seasons, 8 fields, wheat and canola, `profiles.py`); every defect (naming drift, splits/merges, sensor calibration error, messy spreadsheets) injected on purpose and recorded in `ground_truth.json`; also writes [EVAL_QUESTIONS.md](EVAL_QUESTIONS.md) |
| `core/` (`farm_core`) | Shared library: DuckDB ingestion, field identity, reconciliation, profitability, audit log, governance |
| `servers/mcp-*` | Six FastMCP servers exposing `farm_core` as read-only MCP tools |
| `host/` (`farm_host`) | MCP client and router, `farm-ingest` (human confirmation), `farm-cli`, `farm-evals`, `farm-preflight`, `farm-metrics` |
| `web/` (`farm_web`) | `farm-web`, the local Gradio app for growers, a thin layer over `farm_host` |
| `model/` (`farm_model`) | The bounded Gemma layer: question to lookup, the one added sentence, and the 9 checks |
| `scripts/` | `probe_narration.py` and `run_evals.py`, for checking questions against the real model |
| `scripts/demo_site/`, `demo/` | The web demo on GitHub Pages: the app's own page replaying recorded Gemma replies, built from `main` into the `static-site` branch. See [demo/README.md](../demo/README.md) for what to do when a change needs new replies |
| `data/` | The example farms once generated (`synthetic/`, `synthetic-clean/`, `johnson/`), confirmed mappings and the audit log; all gitignored except the farms' `README.md` files |
| `docs/` | Every doc is listed in the [README](../README.md#start-here) |
