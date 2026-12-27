# Architecture

The technical design behind Precision Farm MCP. For the short,
farmer-facing picture, see the [README](../README.md#what-you-see-in-every-answer).

```mermaid
flowchart TD
    Farmer(("Farmer"))

    Farmer -->|"once, interactively,<br/>per new/changed data"| Ingest["farm-ingest"]
    Farmer -->|"any question, in the browser"| Web["farm-web<br/>local web app for growers<br/>Farm 1A / Farm 1B / Farm 2 switch, follow-ups"]
    Dev(("Developer")) -->|"any question, in the terminal"| CLI["farm-cli"]

    Ingest --> Gate["ConfirmationGate<br/>propose → human confirms → persist"]
    Gate --> Store[("confirmed_mappings*.json, one per farm<br/>versioned — a correction appends,<br/>never overwrites")]
    Gate -.-> Audit

    Web -->|"same answer_question() path"| Parser
    CLI --> Parser["Gemma 3 4B<br/>question → validated query — nothing else"]
    Parser --> Router["MCP client / tool router<br/>stdio child processes, no network;<br/>the web app keeps them running"]

    subgraph Servers["MCP servers — non-interactive, query-time, fail closed"]
        FR["field-registry"]
        YH["yield-history"]
        AA["as-applied"]
        CL2["cost-ledger"]
        RE["report-export"]
        WH["weather-history"]
    end

    Router --> Servers
    Store -->|"read-only —<br/>a server can never prompt a human"| Servers
    Servers -->|"unconfirmed ⇒ confirmation_required<br/>refusal, never a guess"| Router
    Servers --> DB[("DuckDB — every season, local files only")]
    Servers -.-> Audit[("audit.jsonl<br/>hash-chained — safe under concurrent<br/>host + server process writes")]

    Router -.->|"every step logged"| Audit
    Router --> Template["Template answer<br/>deterministic lead sentence<br/>(terminal also adds a 'therefore' line)"]
    Router --> Narrator["Gemma 3 4B<br/>may add one sentence of context. Farmer free text<br/>is delimited as untrusted data first"]
    Narrator --> Checks["Verifier — 9 checks<br/>grounded numbers, verdict, 7 meaning checks —<br/>one try — fails ⇒ sentence withheld"]
    Template --> Answer(["Answer<br/>the web app also shows the checks, figures and records"])
    Checks -->|"only if every check passes"| Answer
    Checks --> Records["Records behind the answer<br/>field-registry records_behind, web app only —<br/>fetched after the checks, never seen by Gemma"]
    Records --> Answer
    Checks --> FarmMap["Farm map<br/>field-registry field_map, web app only —<br/>drawn by code after the checks, never seen by Gemma"]
    FarmMap --> Answer
```

Gemma touches a question at exactly two points: parsing it into a
validated query, and adding at most one sentence to an answer a
deterministic template has already written. That sentence is shown only if
it passes all 9 checks in `model/src/farm_model/verification.py`;
otherwise it is withheld and the template answer stands alone. Gemma never
sees raw data, computes a number, or resolves an ambiguous name; the model
layer can't import a database or MCP client
(`model/tests/test_model_bounded.py`).

Confirmation is structural. A server can't prompt a human, so `farm-ingest`
confirms and persists every alias, event and mapping once, with a human
present; servers read that record and refuse (`confirmation_required`)
rather than guess. Every decision lands in one hash-chained,
concurrency-safe audit log. Ledger notes reaching Gemma are delimited as
untrusted, excluded from grounding, and never followed as instructions,
proven against an injected-prompt defect.

## How a question flows in the web app

Built from `web/src/farm_web/app.py`, `host/src/farm_host/cli.py` and
`model/src/farm_model/narrator.py`. Edit this block when that flow changes.

```mermaid
sequenceDiagram
    autonumber
    actor G as Grower
    participant W as Web app<br/>(browser page)
    participant H as Farm host<br/>(plain code)
    participant AI as AI model<br/>(Gemma 3 4B on Ollama)
    participant S as Farm record servers<br/>(6 MCP servers)
    participant C as The 9 checks<br/>(plain code)

    rect rgb(246, 233, 200)
    Note over W,S: When the app opens (once)
    W->>AI: Load Gemma in the background, so the first question doesn't wait for it
    W->>W: First run only: the setup page instead of the app,<br/>until Farm 1A's records are made and loaded
    W->>S: Start Farm 1A's six servers in the background, once its records exist (about 7 s)
    S->>S: Load the farm's records into an in-memory DuckDB copy
    Note over S: Servers stay running, so each lookup takes about 0.2 s
    W->>S: Whole-farm map (field-registry field_map)
    S-->>W: Every field's outline from the boundary file, drawn by code (no AI)
    end

    rect rgb(232, 240, 228)
    Note over G,S: Farm switch (optional)
    G->>W: Pick Farm 1A (clean records), Farm 1B (messy records,<br/>listed once onboarded on the setup page) or Farm 2 (Johnson Farm)
    W->>S: Start that farm's servers, the first time it is picked
    W->>W: Forget the follow-up context (it came from the other farm)
    W->>W: Ask the same question again, so the farms can be compared
    end

    Note over G,C: Asking a question
    G->>W: Type a question and press Enter or "Ask",<br/>or tap an example, a suggested next question, or a field or year on the map
    Note over W: A map click asks, in code, the question being talked about<br/>about the clicked field (or year), or "bad field or bad year?" when there is none
    W->>W: Send it once, then lock the box and buttons ("Looking it up...") until the answer is shown
    W->>H: The question + which farm + follow-up context<br/>(last field, season, question type)
    alt "What can I ask?"
        H-->>W: The 6 question types with one example each, written by code — no AI, nothing looked up
    end
    H->>AI: Turn this question into ONE lookup
    AI-->>H: Question type + field + season (structured JSON)
    alt AI not running
        H-->>W: "Couldn't reach the local model" and the farm-preflight command — nothing is looked up
    else Question out of scope, a season outside the records,<br/>or a field or season the question (or follow-up context) never named
        H-->>W: Polite "I couldn't look that up" — nothing is looked up
    end
    H->>H: Plain code checks the lookup. Years the question didn't name are never used: "last five years" becomes the latest 5 known seasons, in code
    H->>H: Pick the one server and tool for that question type (a fixed table, not AI)
    H->>S: One lookup, e.g. bad_field_or_bad_year("East 80")
    S-->>H: Numbers straight from the records (no AI involved)
    alt Records can't answer (unknown field, missing season)
        H-->>W: The server's reason, shown to the grower
    end
    H->>H: Write the verified answer from a template using only those numbers
    H->>AI: Add at most one sentence of context?<br/>(sees the question, the verified answer, the numbers)
    AI-->>H: One sentence (or "NONE" — nothing to add)
    H->>C: Run the 9 checks on the AI's sentence
    Note over C: 1 Every number appears in your records<br/>2 Agrees with the verified answer<br/>3 Gains are gains, losses are losses<br/>4 Describes the right zones<br/>5 Says correctly whether two records agree<br/>6 Doesn't treat a modeled estimate as a proven cause<br/>7 Doesn't name a cause your records don't show<br/>8 Every number keeps its own unit<br/>9 Any count of years matches your records
    alt All 9 pass
        C-->>H: Passed — sentence is SHOWN, tagged "Added by the AI, then checked"
    else Any check fails
        C-->>H: Failed — sentence is WITHHELD (no second try), the verified answer stands alone
    end
    H->>H: Write every step to the audit log (the terminal also adds a "therefore" line, the web card does not)
    H->>S: Which files, tabs and rows did that lookup read? (field-registry records_behind)
    S-->>H: One entry per file or spreadsheet tab (never shown to the AI or the checks)
    H->>S: Field outlines, yield grid and profit by season for the map (field-registry field_map)
    S-->>H: Map data, drawn by the web app's code (never shown to the AI or the checks)
    H-->>W: Answer + checks + numbers + source + the records list + the map data
    W-->>G: One quiet answer, all of it made by code: headline, calculated sentence, picture,<br/>and a small map with the asked-about field picked out (plus an amber line if the AI's sentence was stopped)
    G->>W: "Show me the proof" (nothing new is looked up: it is already on the page)
    W-->>G: Four cards in the picture's place: which records, what numbers, what the AI added, Gemma without records.<br/>Then the yield grid and season story, and "How we checked it" and "The numbers behind it" (with "Show the records")<br/>folded to one line each. Checks open if one failed,
    Note over W: A refusal shows the whole-farm map, nothing picked out

    rect rgb(232, 236, 246)
    Note over G,W: Follow-ups
    W->>W: Remember field, season and question type (only from a verified answer)
    W-->>G: Up to 3 suggested next questions — each is a full new question, checked from scratch
    G->>W: "New subject" (under the small map) forgets the context,<br/>brings back the full-size whole-farm map and starts over (an answer still on its way is dropped)
    Note over G,W: Asking the same question again repeats it exactly,<br/>not as a follow-up to its own answer
    end
```

## The three hard problems

1. **Field identity across ten years.** A field's name isn't a stable key:
   it drifts in the farmer's own spreadsheet, gets formally renamed, and
   stops meaning anything across a split or merge.
   `core/src/farm_core/field_identity.py` resolves the real ten-year
   timeline from raw files alone, using acreage continuity (not string
   matching) as the signal. It was proven first, as the riskiest piece.
2. **Spreadsheet ingestion with human confirmation.** Every farmer's ledger
   is different. A column mapping is proposed, confirmed once per header
   shape by `farm-ingest` with a human present, and persisted for reuse. An
   MCP server is a non-interactive stdio process and can never ask, so
   query time only reads what was already confirmed, refusing rather than
   guessing if it wasn't.
3. **Reconciliation.** Two independent paths lead to several figures
   (yield monitor vs. scale tickets, ledger cost vs. as-applied cost).
   Where they disagree is a feature, surfaced neutrally, never asserted as
   the farmer's records being wrong.

## Component status

What each piece is and where it lives. What growers see is in
[FARMER_GUIDE.md](FARMER_GUIDE.md); how it is tested is in
[VERIFICATION.md](VERIFICATION.md).

| Component | Status | Where, and what it does |
|---|---|---|
| Confirmation at ingest (`ConfirmationGate`, `farm-ingest`) | Built | `core/governance.py`, `host/ingest_cli.py`. Every name, field change and column mapping confirmed once, persisted, versioned |
| 6 MCP servers | Built | `servers/mcp-*`, sharing `core/server_support.py` (data paths, snapshot, refusals). Read-only tools over `farm_core`; each has at least one question type routed to it (`_INTENT_TO_SERVER` in `host/cli.py`) |
| Weather, soil and as-applied questions | Built | `core/field_conditions.py`. Nitrogen always in lb N/ac (UAN 32% converted from gal/ac); records, never causes |
| Weeding robot | Built | `core/ingest_robot_weeding.py`, `core/field_conditions.herbicide_history`, `as-applied.get_herbicide_history`. A simulated robot ("Prairie Hoe") keeps its own log (`robot_weeding/`, hectares and liters on Farm 1B); its spot spraying is converted and compared with the sprayer's qt/ac seasons of the same crop. Herbicide quantity only, no cost or yield claims |
| Grower web app (`farm-web`) | Built | `web/`. Thin Gradio layer over `farm_host.cli.answer_question`, so it can't drift from the CLI or evals. Local only unless `--lan` |
| Persistent servers | Built | `host/server_pool.py`. Six servers start once (about 7 s), then about 0.2 s per lookup. Restart the app after regenerating data |
| Farm switch | Built | `host/farms.py`. Farm 1A = `data/synthetic-clean` (clean), Farm 1B = `data/synthetic` (messy), Farm 2 = `data/johnson` (a different farm, `generator --farm johnson`); one server pool per farm via `FARM_DATA_DIR`/`FARM_CONFIRM_STORE`. Seasons, example questions and "What can I ask?" text are per farm (`seasons_for`, `examples_for`) |
| Farm map | Built | `core/field_map.py`, `web/farmmap.py`. Field outlines from the boundary files (bounding boxes, normalized to lon/lat on ingest) tinted by crop, full size before an answer and beside a refusal, small beside an answer; the asked-about field's yield-monitor grid is a labelled box in the proof; inline SVG, no basemap, works offline. Clicking a field or a year asks a question. Fetched after the checks, never shown to the AI |
| Headline and picture | Built | `web/pictures.py`, `web/charts.py`. A short headline and one picture per question type (inline SVG), written by code from the lookup's payload and `field_map`'s seasons, never by the AI. Red marks only what is wrong or stands out; for two records that differ, only the gap is red. With nothing to draw, the card shows its key figures |
| "Show me the proof" | Built | `web/proof.py`, `web/static/proof.js`. Four cards in the picture's place that point to the panels and pages holding the detail; the script only toggles classes, and also folds the other suggestions and the examples under **More**. A stopped AI sentence is always announced on the answer itself, never only in the proof |
| "Watch it being checked" | Built | `web/checking.py`, `web/static/checking.js`. The answer card is built finished (numbers marked with what they point to, records chips, 9 check dots, stamps); from the proof, the script hides it and reveals it in order, with dotted lines to the small map, the numbers card and the chips; it never plays by itself. The blocked sentence is copied in from "How we checked it", never put in the card. With reduced motion the lines appear without moving |
| "Same question, two ways" | Built | `model/unaided.py`, `web/compare.py`. On a click, Gemma gets only the question (no records), and what it writes runs through the narrator's 9 checks (`narrator.failed_checks_for`) against the answer's own payload. Shown in place of the answer; logged as an `unaided_answer` entry after the question. Teaching aid only: never part of the answer |
| Season story | Built | `core/season_story.py` adds yield (scale tickets), rain (farm weather), nitrogen (as-applied) and robot rows to `field_map`'s selected field; `web/story.py` draws the SVG page and writes the notes by fixed rules (worst, driest, best, robot; never a cause). Shown in place of the answer; never seen by the narrator |
| "Show the records" | Built | `core/records_behind.py`, `host/records.py`. Files, tabs and rows behind each answer; fetched after the checks, never shown to the AI. File formats: [YOUR_RECORDS.md](YOUR_RECORDS.md) |
| Follow-ups | Built | `host/followups.py`. Only the last verified answer's field, season and question type carry over |
| Template-first narration (`narrate_verified`) | Built | `model/narrator.py`, `model/verification.py`. Template sentence leads; one AI try (`max_attempts=1`), kept only if all 9 checks pass |
| Audit log | Built | `core/audit.py`. Hash-chained, safe under concurrent host and server writes |
| Provenance (`modeled` subtree), grounding split | Built | Every server response; `modeled` holds the weather attribution on `bad_year` verdicts, `null` elsewhere |
| Untrusted-text handling, payload capping | Built | `host/mcp_client.py` (`UNTRUSTED_FREE_TEXT_FIELDS`), `model/narrator.py` |
| Governance metrics (`farm-metrics`) | Built | `core/metrics.py`, `host/metrics_cli.py`, including `attribution_backtest` |
| Weather attribution model | Built | `core/expectation.py` splits a shortfall into `season_effect` and `residual`; `EXPLAIN_SHORTFALL` intent |
| Zone-level profitability | Built | `core/zone_profitability.py`. 2x2 zones per field, as-applied seasons only |
| Readiness check (`farm-preflight`) | Built | `host/preflight_cli.py`. uv, Ollama, model, data and ingest, then a live query |
| Non-interactive ingest (`--auto-approve-synthetic-only`) | Built | Refused outside the example farms' folders, and inside them unless every file still matches the generator's `generated_files.json`, so a grower's records in `data/synthetic/` are never auto-approved; `DEF-ALIASTIE` shows why it must never touch real records |
| Model-free query path (`farm-cli --intent`) | Built | No `ollama.chat` call anywhere on this path |
| "Therefore" line | Built, terminal only | `host/therefore.py`. Template-built, omitted where there is no verdict. `farm-cli` prints it; the web answer card leaves it out so growers see only the calculated sentence and the AI's checked sentence |
| Clear failures (`ParseFailure.kind`, exit codes) | Built | A dead model and an out-of-scope question get different messages; CLIs exit 1 on any refusal |
| **Diverged:** confirmation at query time | — | MCP servers can't prompt a human, so confirmation moved to ingest |
| **Diverged:** zone cost is field-uniform | — | The data has no per-zone cost (ledger is per acre), so only yield is zone-resolved |
| Remote sensing | Deferred | Out of scope by design; not scheduled |
| Agronomy reference data | Deferred | Only needed for an absolute (not relative) expectation model |
| Prescriptive crop model / recommendations | Deferred | Out of scope (see README); not scheduled |
| Live weather / any sync boundary | Deferred | Not scheduled; see below |

## Known future tensions

**Weather is synthetic, on purpose.** With real weather the true split of
a shortfall is unknowable, so an attribution claim would be unfalsifiable.
With generated weather it's known exactly: forcing one season into drought
is correctly attributed to weather, not management
(`core/tests/test_expectation.py`).

Live weather would need a sync boundary and would weaken "no outbound
network" to "no network at query time". **`host/tests/test_no_network.py`
is not weakened in this build**; any change that touches it should update
this section first.

## See also

Every doc is listed in the [README](../README.md#start-here); the phase
history is in [PROJECT_HISTORY.md](PROJECT_HISTORY.md).
