# Precision Farm MCP

1. **Try it** - download the demo application to ask plain-English questions about ten seasons of ND demo data (farm records of costs, yields, profit). Review answers calculated from these files, on your laptop. Never a prediction, never a guess, never sent anywhere. This app uses an open weight AI model + data tools written in Python.  See the ['Quick Start'](https://github.com/lynnlangit/precision-farm-mcp#quick-start) section below on this page for install steps.

3. **[See the demo in your browser](https://lynnlangit.github.io/precision-farm-mcp/)**:
Test a recording of the app in action, click to have it replay answers recorded from the three example farms, with
nothing to install. It can't take questions of your own ([how this demo is made](demo/README.md)).

![The grower web app answering "Was Tree Claim a bad field or just a bad year?" for Farm 2: a large headline, "Bad year, not a bad field", the calculated sentence under it, a small map with Tree Claim picked out, one bar per season with 2021 in red ("2021 lost $143 an acre"), and at the foot "Every number comes from your records" beside a "Show me the proof" button](docs/images/farm-web-answer.png)

## Start here

| You are | Read |
|---|---|
| A grower trying it out | [docs/FARMER_GUIDE.md](docs/FARMER_GUIDE.md): setup, the example farms, loading your own records |
| A grower who wants to check the answers | [docs/YOUR_RECORDS.md](docs/YOUR_RECORDS.md): where the files are, the records behind each answer, the files your own farm needs |
| Leading a session | [docs/EVAL_QUESTIONS.md](docs/EVAL_QUESTIONS.md): 16 demo questions plus follow-up pairs, each with its known-correct answer |
| Teaching the ethics of farm data and AI | [Agricultural Data Ethics](https://github.com/lynnlangit/learning-ethical-ai/tree/main/07-agriculture) (in Learning Ethical AI): data ownership and sharing principles, LLM risks on farm records, a privacy checklist, using this repo as the worked example |
| A developer | [docs/DEVELOPER.md](docs/DEVELOPER.md), [docs/MODELS.md](docs/MODELS.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/VERIFICATION.md](docs/VERIFICATION.md) |

## What you see in every answer

| Part | Written by | What it means |
|---|---|---|
| **The headline** and the sentence under it | Code, not the AI | The answer in a few words, then in full, with its figures. Plain arithmetic on your files. |
| **One picture** | Code, not the AI | Profit by season for "bad field or bad year?", with the year that stands out in red; click a year to ask about it. Every other kind of question has its own: fields ranked by profit, two records side by side, a season's rain against what a crop needs. Red means something is wrong. |
| **The small map** | Code, not the AI | The field you asked about, picked out on your farm. Click another field to ask the same question about it. The full-size map is on the opening screen and comes back with **New subject**. |
| **We stopped the AI's own sentence** (amber) | Code | Shown only when the AI's sentence failed a check. **See what it wrote** shows it, struck out, with the check it failed. |
| **Show me the proof** | Code, and Gemma 3 4B running locally in Ollama | Opens what stands behind the answer, in the picture's place (below). |

**Show me the proof** answers four questions, in order:

| Card | What it shows |
|---|---|
| **1 · Which records did it use?** | The kinds of file, and **Show the records**: every file, tab and row, so you can check by hand |
| **2 · What are the numbers?** | The main figures, and **See all the numbers** for the rest |
| **3 · What did the AI add?** | At most one sentence, one try, kept only if it passes all 9 checks. **▶ Watch it being checked** plays the checking, in about six seconds |
| **4 · What if it had no records?** | **⇄ See both side by side** asks Gemma the same question with none of your records; its numbers are checked and marked red |

Under the cards are the field's 2025 yield readings and **📊 See (field)'s season story**: every season of the field in one picture.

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
curl -LsSf https://astral.sh/uv/install.sh | sh                                           # 1. install uv (Windows: see the guide)
git clone https://github.com/lynnlangit/precision-farm-mcp.git && cd precision-farm-mcp   # 2. get the code
uv run --project web farm-web                                                             # 3. open the app at http://127.0.0.1:7860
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

**Version 0.3.0** · [What's new](CHANGELOG.md)

The MCP design is adapted from
[precision-medicine-mcp](https://github.com/lynnlangit/precision-medicine-mcp).
Apache 2.0, see [LICENSE](LICENSE).
