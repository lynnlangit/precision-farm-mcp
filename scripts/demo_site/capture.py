"""Save the running web app's page, as the browser drew it, for the demo shell.

Gradio draws the page in the browser, so its HTML only exists there. This
opens it in headless Chrome, waits for the main view (past setup), and saves
the drawn page plus the stylesheets it uses into demo/shell/. build.py turns
that into the demo page. Run it again whenever the app's layout changes.

Needs Google Chrome (or CHROME=/path/to/chrome) and the app running with
both farms set up, by default on port 7860:

    uv run --project web farm-web --no-browser &
    uv run --project web --with websockets python scripts/demo_site/capture.py [--url URL]
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path
from urllib.parse import urljoin

from websockets.sync.client import connect

from farm_host.farms import REPO_ROOT

SHELL = REPO_ROOT / "demo" / "shell"
CHROME = os.environ.get(
    "CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
)

# Runs in the page once the main view is up: the page as drawn, and every
# stylesheet it links.
_READY = "!!document.querySelector('#pf-answer') && !!document.querySelector('#pf-question textarea')"
_OPEN_EXAMPLES = "document.querySelector('.pf-example-types > button.label-wrap').click()"
_OPEN_GROUPS = "document.querySelectorAll('.pf-example-group > button.label-wrap').forEach(b => b.click())"
_ANSWERED = (
    "!!document.querySelector('#pf-checks') && "
    "!document.querySelector('#pf-ask').disabled && "
    "!!document.querySelector('.pf-next')"
)
_PENDING = (
    "(() => { const t = document.querySelector('#pf-answer [data-testid=status-tracker]');"
    " return t && !t.classList.contains('hide') ? t.outerHTML : null; })()"
)
_SNAPSHOT = """JSON.stringify({
  html: document.documentElement.outerHTML,
  css: [...document.querySelectorAll('link[rel=stylesheet]')].map(l => l.href),
})"""


class Page:
    def __init__(self, ws_url: str):
        self.ws = connect(ws_url, max_size=None).__enter__()
        self.n = 0

    def call(self, method: str, **params) -> dict:
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": method, "params": params}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == self.n:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg["result"]

    def eval(self, expression: str):
        return self.call("Runtime.evaluate", expression=expression, returnByValue=True)["result"].get("value")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--url", default="http://127.0.0.1:7860/")
    p.add_argument("--port", type=int, default=9333, help="Chrome's debugging port")
    args = p.parse_args()

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        chrome = subprocess.Popen(
            [CHROME, "--headless=new", "--disable-gpu", f"--remote-debugging-port={args.port}",
             f"--user-data-dir={profile}", "--window-size=1280,900", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            for _ in range(50):
                try:
                    targets = json.load(urllib.request.urlopen(f"http://127.0.0.1:{args.port}/json"))
                    break
                except OSError:
                    time.sleep(0.2)
            else:
                raise SystemExit("Chrome didn't start")
            target = next(t for t in targets if t["type"] == "page")
            page = Page(target["webSocketDebuggerUrl"])
            page.call("Page.navigate", url=args.url)
            for _ in range(240):
                time.sleep(0.5)
                if page.eval(_READY):
                    break
            else:
                raise SystemExit("The main view never appeared: is setup finished?")
            time.sleep(3)  # the farm map and the prerequisites arrive just after
            # Gradio draws only what's showing: open the example lists and
            # answer one example, so the follow-up buttons and the two
            # folded panels exist too. build.py puts the page back to how it
            # first looks.
            page.eval(_OPEN_EXAMPLES)
            time.sleep(1)
            page.eval(_OPEN_GROUPS)
            time.sleep(1)
            page.eval("document.querySelector('button.pf-example').click()")
            # What Gradio shows over the answer and the map while it works.
            pending = None
            for _ in range(40):
                time.sleep(0.1)
                pending = page.eval(_PENDING)
                if pending:
                    break
            for _ in range(240):
                time.sleep(0.5)
                if page.eval(_ANSWERED):
                    break
            else:
                raise SystemExit("The example question was never answered: is Ollama running?")
            time.sleep(1)
            snap = json.loads(page.eval(_SNAPSHOT))
        finally:
            chrome.terminate()
            chrome.wait(10)

    if SHELL.exists():
        shutil.rmtree(SHELL)
    (SHELL / "css").mkdir(parents=True)
    names = []
    for href in snap["css"]:
        name = Path(href.split("?")[0]).name
        data = urllib.request.urlopen(urljoin(args.url, href)).read()
        (SHELL / "css" / name).write_bytes(data)
        names.append(name)
    (SHELL / "page.html").write_text(snap["html"])
    if pending:
        (SHELL / "pending.html").write_text(pending)
    (SHELL / "stylesheets.json").write_text(json.dumps(names, indent=1))
    print(f"Saved the page and {len(names)} stylesheets to {SHELL.relative_to(REPO_ROOT)}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
