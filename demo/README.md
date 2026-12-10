# The web demo

A copy of the grower web app that anyone can try in a browser, with nothing
to install, published to GitHub Pages. It is the app itself: the same answer
path, checks, HTML and stylesheets, captured from the running app on every
build. Only Gemma isn't live: its replies were recorded once, from the real
model, and are played back. So every answer is one the app really gives, and
the demo can't take questions nobody recorded (it says so when it has none).

**It rebuilds itself.** Every push and pull request runs
[.github/workflows/pages.yml](../.github/workflows/pages.yml), which builds
the demo from the app as it is in that commit, clicks through it in a
browser, and, on `main`, publishes it. No Ollama is involved.

## When you change the app

| You changed | What to do |
|---|---|
| How it looks: CSS, layout, wording on the page, labels, the map, Gradio's version | Nothing. The next build captures the page as it now is. |
| Answer logic that doesn't change what Gemma is asked (a template sentence, a figure, a table, a follow-up suggestion) | Nothing. The pipeline reruns for real; only Gemma's replies are played back. |
| What Gemma is asked: a prompt, a payload it reads, an example question, the model | The build lists the questions with no recorded reply (and fails if an example is one of them). Record them (below), commit `demo/gemma-replies.jsonl`. |
| The demo page's own behaviour | Edit `scripts/demo_site/demo.js` or `demo.css`, then build and try it (below). |

To see a pull request's demo before it's merged, download the
`github-pages` artifact from its **Web demo** run, unzip it, and serve it
with `python3 -m http.server`. The run's summary lists any answers it
couldn't build.

## Building it on your own computer

One command builds `demo/site/` and serves it at http://127.0.0.1:8000:

```bash
uv run --project web --with websockets --with beautifulsoup4 python scripts/demo_site/make.py --serve
```

It needs Google Chrome or Chromium (set `CHROME=/path/to/it` if it isn't
found), but not Ollama. It doesn't touch `data/`: the demo makes its own copy
of both example farms in `demo/.build/` (seed 42, every name and mapping
auto-approved, exactly as CI does), so every build reads the same records.

To record the replies a change needs, start Ollama with `gemma3:4b` and add
`--record`: only the requests that aren't recorded yet go to Gemma, so after
a small change it takes minutes, not the hour a first recording takes. Add
`--prune` to drop replies nothing asks for any more. Then commit the file:

```bash
uv run --project web --with websockets --with beautifulsoup4 python scripts/demo_site/make.py --record --prune
git add demo/gemma-replies.jsonl
```

Other options: `--no-capture` reuses the last page capture (quicker when
you're only changing `demo.js`), `--no-smoke` skips the browser check,
`--explore N` records up to N more questions (below), `--fresh-farms` remakes
the demo's farms, `--strict` fails when an example has no answer (CI uses it).

## What's recorded

The questions the page offers: its 14 example questions and "What can I
ask?", each on both farms (switching farms asks the same question again),
so 30 answers. A suggested next question, a field on the map or a year that
leads to an answer the demo doesn't have is shown faded, with a tooltip,
and clicking it says the demo has no recorded answer. `--explore N`
records up to N of those too, breadth first, if you want the demo to go
further (each new one needs its Gemma replies recorded).

## How it works

| File | What it does |
|---|---|
| `scripts/demo_site/make.py` | The one command: farms, answers, capture, build, browser check, report |
| `scripts/demo_site/gemma_replay.py` | Stands in for Ollama: replays each request's recorded reply, or (with `--record`) asks Gemma and keeps the reply. A missing reply is an error, never a quiet "model not running" answer |
| `scripts/demo_site/demo_env.py` | The demo's own copy of both farms, in `demo/.build/data/` |
| `scripts/demo_site/record.py` | Asks every question through the app's own answer path and saves the HTML the app shows |
| `scripts/demo_site/serve.py` | Runs the real app with replies played back and the demo's farms |
| `scripts/demo_site/capture.py` | Saves the app's page as headless Chrome draws it (Gradio draws in the browser) |
| `scripts/demo_site/build.py` | Turns that page into `demo/site/index.html`: Gradio's scripts out, `demo.js` in. Stops with a clear message if the page lacks something the demo needs |
| `scripts/demo_site/demo.js`, `demo.css` | The page without a server: every click looks up its recorded answer |
| `scripts/demo_site/smoke.py` | Clicks through the built demo in Chrome, as a visitor would |
| `demo/gemma-replies.jsonl` | Gemma's recorded replies, one per line, sorted, keyed by the exact request. The only build input that's committed |
| `web/tests/test_demo_replay.py`, `test_demo_site.py` | The replay layer's rules, and checks on a built site |

A request's key ignores what changes between runs without changing its
meaning: timestamps (when a farm's snapshot was built) and the folders the
farms were read from. `demo/.build/`, `demo/shell/` and `demo/site/` are
build output and aren't committed.
