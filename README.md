# Precision Farm MCP

**Version 0.3.0** · [What's new](CHANGELOG.md)

Ask a plain-English question about ten seasons of your own farm records
(costs, yields, profit) and get an answer calculated from your own files,
on your own laptop. Never a prediction, never a guess, never sent anywhere.

**[Try the demo in your browser](https://lynnlangit.github.io/precision-farm-mcp/)**:
the app itself, replaying answers recorded from the three example farms, with
nothing to install. It can't take questions of your own ([how it's made](demo/README.md)).

![The grower web app answering "Was Marginal Eighty a bad field or just a bad year?" for Farm 1A: the farm map with Marginal Eighty outlined and its 2025 yield in a labelled box, the green calculated sentence with the records it came from, the real Gemma sentence with its 9 check marks (passed all 9), and the profit-by-season strip (lost money in all 10)](docs/images/farm-web-answer.png)

## Start here

| You are | Read |
|---|---|
| A grower trying it out | [docs/FARMER_GUIDE.md](docs/FARMER_GUIDE.md): setup, the example farms, loading your own records |
| A grower who wants to check the answers | [docs/YOUR_RECORDS.md](docs/YOUR_RECORDS.md): where the files are, the records behind each answer, the files your own farm needs |
| Leading a session | [docs/EVAL_QUESTIONS.md](docs/EVAL_QUESTIONS.md): 16 demo questions plus follow-up pairs, each with its known-correct answer |
| Teaching the ethics of farm data and AI | [Agricultural Data Ethics](https://github.com/lynnlangit/learning-ethical-ai/tree/main/09-agriculture) (in Learning Ethical AI): data ownership and sharing principles, LLM risks on farm records, a privacy checklist, using this repo as the worked example |
| A developer | [docs/DEVELOPER.md](docs/DEVELOPER.md), [docs/MODELS.md](docs/MODELS.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/VERIFICATION.md](docs/VERIFICATION.md) |

## What you see in every answer

| Part | Written by | What it means |
|---|---|---|
| The map, the **yield** box and **profit by season** (strip) | Code, not the AI | Every field from your boundary file, tinted by crop; the one you asked about outlined, its yield readings in a labelled box under the map, and red or green squares for each season's loss or profit. Click a field or a year to ask about it. |
| **Calculated from your records** (green) | Code, not the AI | Plain arithmetic on your files. Always comes first. |
| **Added by the AI, then checked** (blue) | Gemma 3 4B, running locally in Ollama | At most one sentence, one try. Shown only if it passes all 9 checks; otherwise withheld, and **How we checked it** shows what it tried to say, struck out. |
| **How we checked it** / **The numbers behind it** | Code | The 9 checks, the exact figures, and **Show the records**: every file, tab and row used, so you can check by hand. |
| **▶ Watch it check again**, **⇄ What would Gemma say without your records?**, **📊 See (field)'s season story** | Code (the comparison also asks Gemma once more) | Replay the six-second check, see what Gemma guesses with no records (its numbers checked and marked red), or see every season of the field in one picture. |

The web app comes with made-up North Dakota example farms:

| Farm | What it is |
|---|---|
| **Farm 1A** · clean records | 11 corn and soybean fields, 2016-2025 |
| **Farm 1B** · messy records | The same farm with the mistakes real records have; its record checks catch them |
| **Farm 2** · Johnson Farm | A different farm near Minot: 8 fields of spring wheat, canola and soybeans, 2018-2025, with its own map and numbers |

Ask "Was Tree Claim a bad field or just a bad year?" on Farm 2 and you get
an answer from its records; ask it on Farm 1A and the app says there is no
field by that name, because the answer comes from the records, not from
the AI. On Farm 1A and 1B, a small weeding robot (the made-up "Prairie
Hoe") did West 120's weed control in 2025 and kept its own log, so you can
ask "Did the robot cut my herbicide use on West 120?" and see a new
machine's records joined with the sprayer's.

## Quick start

Three steps in a terminal; the [Farmer Guide](docs/FARMER_GUIDE.md)
explains each one.

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh     # 1. install uv (Windows: see the guide)
git clone https://github.com/lynnlangit/precision-farm-mcp.git && cd precision-farm-mcp   # 2. get the code
uv run --project web farm-web                       # 3. open the app at http://127.0.0.1:7860
```

The page does the rest, one button at a time, with a progress bar: install
the tools (one click, asks first; the only download besides the model), start
[Ollama](https://ollama.com) (or a link to install it) and download the AI
model, while the example farms (Farm 1A and Farm 2) get ready by themselves, offline. Optional afterwards:
make Farm 1B's messy records and answer its questions, to see how real
records are onboarded. The terminal commands for each step are in
[docs/DEVELOPER.md](docs/DEVELOPER.md#setup-from-the-terminal).

**What v1 doesn't do:** no yield prediction, no recommendations, no crop
simulation, no satellite or drone imagery. It looks back at your records
only.

The MCP design is adapted from
[precision-medicine-mcp](https://github.com/lynnlangit/precision-medicine-mcp).
Apache 2.0, see [LICENSE](LICENSE).
