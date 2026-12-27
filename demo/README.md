# The web demo

A copy of the grower web app that anyone can try in a browser, with nothing
to install, published to GitHub Pages. It is the app itself: the same answer
path, checks, HTML and stylesheets, captured from the running app on every
build. Only Gemma isn't live: its replies were recorded once, from the real
model, and are played back. So every answer is one the app really gives, and
the demo can't take questions nobody recorded (it says so when it has none).

**Where it lives.** The built site is never on `main`. It's in `docs/` on
the `static-site` branch, which holds nothing else, and GitHub Pages serves
it from there (one-time setup: **Settings > Pages > Build and deployment >
Source: Deploy from a branch**, branch `static-site`, folder `/docs`). No
GitHub Actions: you rebuild and publish it from your own computer with one
command, whenever the app has changed enough to show.

## Updating it after a change to the app

```bash
uv run --project web --with websockets --with beautifulsoup4 python scripts/demo_site/make.py --publish --push
```

That builds the demo from the app as it is in your checkout, clicks through
it in headless Chrome, commits it to `docs/` on `static-site` (in a
temporary worktree, so your own branch doesn't change) and pushes it; Pages
updates a minute later. Leave out `--push` to look first
(`git push origin static-site` when you're happy), or use `--serve` instead
to try it at http://127.0.0.1:8000 without publishing.

It needs Google Chrome or Chromium (set `CHROME=/path/to/it` if it isn't
found), but not Ollama: Gemma's replies are played back from
`demo/gemma-replies.jsonl`. It doesn't touch `data/`: the demo makes its own
copy of the three example farms in `demo/.build/` (seed 42, every name and mapping
auto-approved), so every build reads the same records.

| You changed | What to do |
|---|---|
| How it looks: CSS, layout, wording on the page, labels, the map, Gradio's version | Just run the command. It captures the page as it now is. |
| Answer logic that doesn't change what Gemma is asked (a template sentence, a figure, a table, a follow-up suggestion) | Just run the command. The app's answer path reruns for real; only Gemma's replies are played back. |
| What Gemma is asked: a prompt, a payload it reads, an example question, the model | The build lists the questions with no recorded reply and won't publish. Add `--record` (below). |
| The demo page's own behaviour | Edit `scripts/demo_site/demo.js` or `demo.css`, try it with `--no-capture --serve`, then publish. |

To record the replies a change needs, start Ollama with `gemma3:4b` and add
`--record`: only the requests that aren't recorded yet go to Gemma, so it
takes a minute or two after a small change (recording everything from scratch
takes about 50 minutes). `--prune` drops replies nothing asks for any more.
Commit the file to `main`, so the next build needs no Gemma:

```bash
uv run --project web --with websockets --with beautifulsoup4 python scripts/demo_site/make.py --record --prune --publish
git add demo/gemma-replies.jsonl
```

Other options: `--no-capture` reuses the last page capture (quicker when
you're only changing `demo.js`), `--no-smoke` skips the browser check,
`--explore N` records up to N more questions (below), `--fresh-farms` remakes
the demo's farms, `--strict` fails when an example has no answer.
`scripts/demo_site/publish.py [--push]` publishes a site already built.

## What's recorded

The questions the page offers, on all three farms (switching farms asks the
same question again, so a field from another farm gets its "no field by that
name" answer): Farm 1's 15 example questions and Farm 2's 11, "What can I ask?", and every
field on the farm map. Then every map button on those answers (each field,
each year in the profit picture), the same question about each of the field's
other seasons, and so on from the answers those lead to, until there's
nothing new: a map button asks a templated question
(`farm_host.followups.map_question`), so this is a fixed set, about 1,500
answers. Every map button in the demo works.

Every answer also keeps its season story page ("See ...'s season story",
drawn by code, so no Gemma). The example questions also keep their "Same
question, two ways" page: Gemma asked the question with none of the
records, one more recorded reply each. Other answers don't have that
card in the demo's proof.

The suggested next questions under an answer aren't recorded unless you add
`--explore N` (up to N of them, breadth first); one the demo has no answer
for is shown faded, with a tooltip, and clicking it says so. The first
suggestion shown is one the demo can answer, when there is one.

## How it works

| File | What it does |
|---|---|
| `scripts/demo_site/make.py` | The one command: farms, answers, capture, build, browser check, report, publish |
| `scripts/demo_site/publish.py` | Commits `demo/site/` as `docs/` on the `static-site` branch, in a temporary worktree |
| `scripts/demo_site/gemma_replay.py` | Stands in for Ollama: replays each request's recorded reply, or (with `--record`) asks Gemma and keeps the reply. A missing reply is an error, never a quiet "model not running" answer |
| `scripts/demo_site/demo_env.py` | The demo's own copy of both farms, in `demo/.build/data/` |
| `scripts/demo_site/record.py` | Asks every question through the app's own answer path and saves the HTML the app shows |
| `scripts/demo_site/serve.py` | Runs the real app with replies played back and the demo's farms |
| `scripts/demo_site/capture.py` | Saves the app's page as headless Chrome draws it (Gradio draws in the browser) |
| `scripts/demo_site/build.py` | Turns that page into `demo/site/index.html`: Gradio's scripts out, `demo.js` in. Stops with a clear message if the page lacks something the demo needs |
| `scripts/demo_site/demo.js`, `demo.css` | The page without a server: every click looks up its recorded answer |
| `proof.js`, `story.js`, `compare.js` (written by `build.py`) | The app's own scripts that open and close **Show me the proof**, **More**, the season story and "Same question, two ways" |
| `scripts/demo_site/smoke.py` | Clicks through the built demo in Chrome, as a visitor would |
| `demo/gemma-replies.jsonl` | Gemma's recorded replies, one per line, sorted, keyed by the exact request. The only build input that's committed |
| `web/tests/test_demo_replay.py`, `test_demo_site.py` | The replay layer's rules, and checks on a built site |

A request's key ignores what changes between runs without changing its
meaning: timestamps (when a farm's snapshot was built) and the folders the
farms were read from. `demo/.build/`, `demo/shell/` and `demo/site/` are
build output and aren't committed to `main`.
