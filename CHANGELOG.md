# Changelog

Every package (generator, core, model, host, web and the six MCP servers)
carries the same version. PR-by-PR detail is in
[docs/PROJECT_HISTORY.md](docs/PROJECT_HISTORY.md).

## Unreleased

| Area | What changed |
|---|---|
| Watch it get checked | Every answer now plays, in about six seconds, the checking it went through: each number in the calculated sentence lights up with a dotted line to the field on the map, the year on the profit strip or the new **From your records** chips; the AI's sentence arrives and its 9 checks tick one by one; it keeps a "Passed all 9 checks" stamp or is pulled out of the answer. A click skips it, **Watch it check again** replays it, reduced motion turns it off. Also in the web demo |
| Same question, two ways | **⇄ What would Gemma say without your records?** under each answer asks Gemma the question with no records, like a chatbot, and puts its answer beside the one from the records. The same 9 checks run on it; numbers your records don't have are marked red, and a "What to notice" line sums up the difference. Logged on the Question flow page as "Gemma alone (comparison)". In the web demo for the example questions only (replies recorded once) |
| Season story | **📊 See <field>'s season story** under an answer opens one field's seasons in one picture: crop, profit per acre, yield, rain, nitrogen, and a weeding robot row where the robot ran. The answer's season is picked out; numbered notes, written by code, mark the worst, driest and best seasons without naming a cause. Also in the web demo |
| Weeding robot | Both example farms get a season of simulated weeding-robot data, inspired by small autonomous weeding robots growers saw at Grand Farm: the made-up "Prairie Hoe" did West 120's weed control in 2025 (corn), pulling most weeds with a blade and spot-spraying the rest, in place of the broadcast sprayer. It keeps its own log, `robot_weeding/robot_passes_YYYY.csv`; on Farm 1B it logs hectares and liters, which are converted. New as-applied tool `get_herbicide_history`, new question type, eval 16 "Did the robot cut my herbicide use on West 120?" (0.55 qt/ac averaged over the field against 2.73 in the three sprayer corn years, 80% less) and follow-up F7, and a sixth example type, "Weeding robot". Herbicide quantity only: an AI sentence that claims the robot saved money or raised yield fails the unsupported-cause check |
| Farm 1A and Farm 1B | The two example farms are renamed **Farm 1A** (clean records) and **Farm 1B** (messy records), in the app and the docs, and the top-bar switch reads **Farm 1A · clean records / Farm 1B · messy records**. They are the same farm and the same seasons, recorded two ways, so the field names stay the same on both. Their code keys are now `farm1a` and `farm1b` (were `farm1`, `farm2`; eval ids `farm1a-evalN`, `run_evals.py --farm farm1a`), so a third, different farm can join later without "farm2" meaning two things. Question logs written before keep their farm on the Question flow page. The data folders (`data/synthetic-clean`, `data/synthetic`) are unchanged |
| Farm 2 · Johnson Farm | A third example farm that really is different, so it's plain the answers come from the records: **Farm 2 · Johnson Farm**, near Minot, with 8 fields (Tree Claim, Pothole Half, Souris Bottom, Coteau Hill, Wolf Creek 160, Burlington Flats, Schoolhouse Half, Section 9 North) of spring wheat, canola and soybeans, seasons 2018-2025 with a drought in 2021, and fully clean records (no weeding robot). The switch reads **Farm 1A · clean records / Farm 1B · messy records / Farm 2 · Johnson Farm**; Farm 2 has its own map, example questions, "What can I ask?" text and 12-question answer key (`farm-evals`). Ask "Was Tree Claim a bad field or just a bad year?" on Farm 2, then on Farm 1A, which has no such field and says so. Setup makes Farm 2 after Farm 1A; the map and season story colour wheat and canola. Developers: `generator --farm johnson`, `data/johnson`. Farm 1A and 1B records are unchanged |
| Auto-approval guard | `farm-ingest --auto-approve-synthetic-only` now checks the files, not just the folder. The generator writes `generated_files.json`, a fingerprint of every file it wrote, and auto-approval runs only while the folder holds exactly those files, unchanged. Growers who follow the Farmer Guide and put their own records in `data/synthetic/` are always asked to confirm names and columns ([#88](https://github.com/lynnlangit/precision-farm-mcp/issues/88)). Example data generated before this change has no fingerprint: generate it again |
| Data ethics link | The README's **Start here** table and the docs index link to [Agricultural Data Ethics](https://github.com/lynnlangit/learning-ethical-ai/tree/main/09-agriculture) in Learning Ethical AI, which uses this project as its worked example |

## 0.3.0 (December 2026)

The grower web app gets a farm map, crops per field, setup in the browser, a
desktop icon, a Question flow page and a decluttered layout; a web demo can be
tried with nothing to install; and developers can compare models. PRs #32–#67.

The eval and rounding fixes (season windows, same cents on every platform,
refusal labels, eval report, season-count check, eval 3 and 9 wording) came
from Brick Ellis working with Lynn (#43, #44).

| Area | What changed |
|---|---|
| Version on screen | The web app's footer line and the Question flow page show the version ("Precision Farm v0.3.0") |
| "Last five years" | The example question "Which fields made money in the last five years?" is answered again instead of refused. gemma3:4b leaves out the count for it (no years, no window), which failed validation; the parser now reads a window the question states ("last five years", "past 3 seasons", "last year") itself, as it already reads named years, and fills it in. A question with no window at all is still refused |
| Web demo | The app can be tried in a browser with nothing to install, on GitHub Pages: its own page and its answers to the example questions and every map button (each field and year) on both farms, with Gemma's replies recorded once from the real model and played back (`demo/gemma-replies.jsonl`). One command, `scripts/demo_site/make.py --publish --push`, rebuilds it from the app as it is (no Ollama needed), clicks through it in a browser, and publishes it to `docs/` on the `static-site` branch, so the built site never sits on `main`. A change to what Gemma is asked lists the questions to record with `--record`. See [demo/README.md](demo/README.md) |
| Decluttered web app | One slim top bar (title, Farm 1 / Farm 2 switch, question box, Ask) instead of the banner and headings; the map takes the bigger left side with larger field names; the yield grid moved out of the field into a labelled box under the map; the answer leads with the green and blue sentences, then the year strip ('16 to '25, crop named once in the heading); "Ask next" are small chips; How we checked it and The numbers behind it fold right under the answer; a withheld sentence shows struck out with only the failed check (the passed ones fold away); one footer line; the Question flow page is white too |
| Farm map | The web app leads with a map of the farm, the way CellGemma puts the cell in the middle: every field from the boundary file, the asked-about field picked out with its yield-monitor readings averaged into a grid, and a strip of profit by season (red for a loss) at the top of the answer. Click a field to ask the question being talked about (what was applied in 2023, say) about that field, or "bad field or bad year?" when nothing has been asked; click a year to ask it about that year. Drawn by code from the new `field_map` tool on field-registry (outlines in lon/lat whatever CRS each season's file declares), after the checks, never seen by the AI. The question box now runs across the top, the page background is white, and the green and blue sentences and folded checks are unchanged |
| Crops on the map | Each field on the map is tinted by the crop it grew that season (corn gold, soybeans green, anything else plain) with its crop under the acres where there is room, and a key under the map: "Crops in 2025: Corn · 7 fields, Soybeans · 4 fields". The answer card says "East 80 grew corn in 2025", and each year on the profit strip shows that year's crop (corn / soy), so the rotation is visible at a glance. From the boundary files, by code, never by the AI |
| Setup in the browser | A new computer needs three terminal commands: install uv, get the code, `uv run --project web farm-web`. The page then walks through the rest with a progress bar ("3 of 5 done") and one button for the next step: install the tools (one click, asking first: every add-on except Ollama and the model), start Ollama (or a link to install it) and download `gemma3:4b` with a live progress bar and the time left ("about 13 minutes left", from the last 15 seconds' speed). Before each download, a pre-flight check: too little free space stops it with how much to free up and **Check again**; little memory (under 8 GB) or no internet is a warning. Meanwhile the example farm (Farm 1) gets ready by itself, offline, as soon as the tools are there: records made and loaded, lookup tools started. Optional afterwards, "See how messy records are onboarded": make Farm 2's records and answer its 14 questions one at a time (pick **Home Quarter** for "Hom Corner"; **No** stops without guessing and keeps earlier answers). Farm 2 joins the farm picker once it's done. **Add a desktop icon** puts a double-click Precision Farm launcher on the desktop (Mac `.command`, Windows `.bat`, Linux `.desktop`), so opening it again needs no terminal; opening it while it's already running just brings the page back. Each step has **Step-by-step help** in plain words for someone who has never used a terminal, for Mac, Windows or Linux (this computer's shown, the others folded away), with **Copy** buttons beside anything to paste; it opens by itself for the current step. The Farmer Guide's first three steps are written the same way. Same code as `farm-ingest`: same confirmed-mappings file, same audit events. Shows again only if something stops working. Terminal steps moved to [docs/DEVELOPER.md](docs/DEVELOPER.md#setup-from-the-terminal) |
| Desktop icon | On a Mac the icon shows the Precision Farm picture (prairie sky over fields) instead of a blank page, and its window opens clean and titled "Precision Farm" with one plain line, "Precision Farm is open in your browser: http://127.0.0.1:7860. Leave this window open while you use it", instead of Gradio's developer lines. The main page now offers **Add a desktop icon** at the bottom for anyone who skipped setup, and **Update the desktop icon** when the icon is from an older version |
| Speed | Gemma stays loaded for 60 minutes between questions (Ollama's default is 5), `farm-web` loads Gemma at start, the AI sentence is capped at 120 tokens (only its first sentence was ever kept), and the audit log records Ollama's load, read and write times per call (`model_timing`). No answer changes. See [docs/MODELS.md](docs/MODELS.md#speed-settings) |
| Comparing models | Developers only: `farm-evals --models gemma3:4b phi4-mini granite4:micro` grades the 15 eval questions (plus 4 on Farm 1) against the answer key for each model and writes a side-by-side table to `data/model_comparison.md`; `farm-cli --model` and `scripts/run_evals.py --model` ask with another Ollama model. The web app still always uses `gemma3:4b`. See [docs/MODELS.md](docs/MODELS.md) |
| "What can I ask?" | Questions about the tool itself ("What can I ask?", "What questions can you answer?") get a list of the 5 question types with one example each, written by code from the same list as the example buttons: no AI, nothing looked up. Refusals never show raw error text (the reason stays in the audit log), and "couldn't match" refusals point to "Example questions (5 types)" |
| Question flow | New page at `/history`, linked once at the bottom of the web app: a service map of where questions went (question reader, the six MCP servers, AI sentence writer, 9 checks, shown / withheld / not looked up) with counts, average seconds and refusals on every step; click a circle for its breakdown. Pick one session or all time. The question-by-question cards are folded under the map. Checks the log's hash chain and says if anything was edited |
| Audit log | Each question now records `source` (web or cli), `farm` and `session_id`; each answer records the green `lead` and the blue `shown_text`. Older entries still read; the page says what they didn't save |
| Icons | Small line icons where they carry meaning: a calculator on the green "Calculated from your records" label, an AI sparkle with a check on the blue "Added by the AI, then checked" label, a shield and a table on "How we checked it" and "The numbers behind it", and one per example question type. Inline SVG, no new dependencies, hidden from screen readers |
| Answer card | The gold "What that means" section is gone: it restated the calculated answer and could be mistaken for AI text. The card now has two parts, calculated (green) and added by the AI, then checked (blue). `farm-cli` still prints its "Therefore:" line |
| README | New hero screenshot with the icons and without the gold line; "What you see in every answer" is a table naming who writes each part |
| Home screen | Example questions nest under one "Example questions (5 types)" row; farm description line and the duplicate "When the AI is stopped" group removed (#34) |
| Docs | README shortened from 115 to 57 lines; developer notes moved to [docs/DEVELOPER.md](docs/DEVELOPER.md) (#33) |
| Tests | Host tests never touch the app's own state under `data/` (#32) |
| Season windows | "Last five years" always means the latest five known seasons: years the model picks itself are replaced in code, and a single season the question never names is refused (`season_not_named`) |
| Same cents on every platform | Profit is computed in exact Decimal, revenue and cost settled to the cent like the answer key: a float SUM had put eval 4's Marginal Eighty at -$112,044.66 on a Mac and -$112,044.65 on Linux. Eval 4 tests now expect -$112,044.66; YOUR_RECORDS' worked example is -$16,921.40 |
| Withheld-sentence demo | `test_withheld_sentence_demo` is xfail: it records the model's wording on one machine, not code behaviour |
| Refusal labels | `refusal_kind` is the parser's own kind (`out_of_scope`, `invalid_output`, ...), not a catch-all `unparseable` |
| Eval report | `scripts/run_evals.py` writes each eval question's expected answer next to the app's actual answer |
| Season-count check | A 9th check, `season_count`: an AI sentence that counts years or seasons ("over the past five years") must use a count the records hold, and can't compare a season with the "previous N" that include it |
| Eval 3 Therefore line | No longer repeats the answer's first sentence; it states the verdict ("5 of its 6 recorded seasons had no loss") |
| Eval 9 wording | The eval doc says the app checks the ledger against its own as-applied estimate, which lands near the correct entry, not on it |

## 0.2.0 (November 2026)

The grower web app grows up: follow-up questions, two example farms, all six
MCP servers in the demo, and a "Show the records" view behind every answer.
PRs #15–#31.

| Area | What changed |
|---|---|
| Follow-up questions | Ask a follow-up and the app keeps the subject ("Talking about:" line, "Ask next" buttons); "↺ New subject" starts over (#15, #25) |
| Two example farms | Farm 1 (clean records) / Farm 2 (messy records) picker; Riverside renamed Sheyenne Bottom (#17) |
| All six MCP servers | Weather, soil and as-applied questions now answered (evals 12–15), with a `units` check (#18) |
| Faster answers | MCP servers stay running between questions: about 4 s to about 0.2 s per lookup (#16) |
| Withheld AI sentence | The answer card shows when the AI sentence was withheld; one AI try by default so the demo works with real Gemma (#19, #21) |
| Question box | Each question is sent exactly once (Enter to send, locked while answering); browser tests added (#22) |
| Clearer UI | Slim banner, checks and numbers folded to one line each, bigger text (#25) |
| Show the records | Lists the files, tabs and rows behind each answer (`records_behind` tool); new [docs/YOUR_RECORDS.md](docs/YOUR_RECORDS.md) (#27, #28) |
| Docs | Question-flow diagram in ARCHITECTURE.md; second docs review; multi-turn pairs in EVAL_QUESTIONS.md; README screenshots retaken with real Gemma (#20, #23, #24, #26) |
| CI | One Ubuntu PR check (about 3–4 min, tests run 4 at a time); real-model job manual only; Windows dropped from CI (#29, #30) |

## 0.1.1 (November 2026)

Docs reviewed against the code; all packages, generator included, on one
version (#14). Also includes the grower web app (`farm-web`) (#11–#13).

## 0.1.0 (November 2026)

Eval fix plan P0–P5: answer key matches the raw files, template-first
narration with semantic checks, CLI cleanup for live demos, and tests for all
11 eval questions (#2–#10).
