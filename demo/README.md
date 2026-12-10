# The web demo

`demo/site/` is a static copy of the grower web app that anyone can try in a
browser, with nothing to install. It is published to GitHub Pages by
[.github/workflows/pages.yml](../.github/workflows/pages.yml).

It is the app's own page: the same HTML and stylesheets, captured from the
running app. Instead of a server, it replays answers that were recorded from
the real app, so every answer was calculated from the example farms' records
and every AI sentence was really written by Gemma and checked. What it can't
do is answer a question nobody recorded, so typing your own question only
works for the ones it has. It says so when it doesn't have one.

## What's recorded

Every example question on both farms, "What can I ask?", every field on the
map, and then, breadth first, everything those answers let you click: the
suggested next questions, the fields on the map, the years on the season
strip, and the same question on the other farm. `answers/index.json` lists
them all.

Each question is asked as a first question. In the app, a click carries the
last answer's field and season along, but every question the page can send
names its field and season in full, so the answers are the same.

## Setting up GitHub Pages

Once: in the repository's **Settings > Pages**, set **Source** to
**GitHub Actions**. Each push to `main` that changes `demo/site/` then
publishes it, at `https://<owner>.github.io/<repository>/`.

## Rebuilding it

Rebuild when the app's look or its answers change. You need Ollama with
`gemma3:4b`, both example farms set up (the app's setup page does this), and
Google Chrome. From the repository root:

```bash
# 1. Record the answers (resumes where it left off; --fresh to start over)
uv run --project web python scripts/demo_site/record.py --max 1200

# 2. Capture the app's page, as the browser draws it
uv run --project web farm-web --no-browser &
uv run --project web --with websockets python scripts/demo_site/capture.py

# 3. Build demo/site/index.html from the capture
uv run --project web --with beautifulsoup4 python scripts/demo_site/build.py

# 4. Try it locally (answers are fetched, so it needs a web server)
python3 -m http.server -d demo/site 8000
```

`web/tests/test_demo_site.py` checks the result: every example is recorded
on both farms, every file the page loads exists, and no file names a folder
on the computer it was made on.

| Path | What it is |
|---|---|
| `scripts/demo_site/record.py` | Asks the questions through the app's own answer path and saves the HTML it shows |
| `scripts/demo_site/capture.py` | Saves the running app's drawn page and stylesheets to `demo/shell/` |
| `scripts/demo_site/build.py` | Turns the capture into `demo/site/index.html` |
| `scripts/demo_site/demo.js`, `demo.css` | The page's behaviour without a server, and the "this is a demo" line |
| `demo/shell/` | The capture build.py starts from |
| `demo/site/` | What Pages serves |
