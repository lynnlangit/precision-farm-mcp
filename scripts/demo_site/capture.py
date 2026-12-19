"""Save the running web app's page, as the browser drew it, for the demo shell.

Gradio draws the page in the browser, so its HTML only exists there. This
opens it in headless Chrome, waits for the main view (past setup), and saves
the drawn page plus the stylesheets it uses into demo/shell/. build.py turns
that into the demo page. Run it again whenever the app's layout changes.

make.py runs it against the app started by serve.py (Gemma replayed, the
demo's own farms). By hand, with the app running on port 7860:

    uv run --project web --with websockets python scripts/demo_site/capture.py [--url URL]

Needs Google Chrome or Chromium (or CHROME=/path/to/it).
"""

from __future__ import annotations

import argparse
import contextlib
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
_CHROMES = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
)


def find_chrome() -> str:
    if os.environ.get("CHROME"):
        return os.environ["CHROME"]
    for candidate in _CHROMES:
        found = candidate if Path(candidate).is_file() else shutil.which(candidate)
        if found:
            return found
    raise SystemExit("No Chrome or Chromium found: set CHROME=/path/to/chrome")

# Runs in the page once the main view is up: the page as drawn, and every
# stylesheet it links.
_READY = "!!document.querySelector('#pf-answer') && !!document.querySelector('#pf-question textarea')"
# Every farm's example list (Farm 2's is on the page but hidden).
_OPEN_EXAMPLES = "document.querySelectorAll('.pf-example-types > button.label-wrap').forEach(b => b.click())"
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
        self.errors: list[str] = []  # uncaught page errors, once Runtime.enable is called

    def call(self, method: str, **params) -> dict:
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": method, "params": params}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("method") == "Runtime.exceptionThrown":
                details = msg["params"]["exceptionDetails"]
                self.errors.append(details.get("exception", {}).get("description") or details.get("text"))
            if msg.get("id") == self.n:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg["result"]

    def eval(self, expression: str):
        return self.call("Runtime.evaluate", expression=expression, returnByValue=True)["result"].get("value")


@contextlib.contextmanager
def chrome(debug_port: int = 9333):
    """Headless Chrome, as one Page to drive; closed afterwards."""
    flags = ["--headless=new", "--disable-gpu", f"--remote-debugging-port={debug_port}",
             "--window-size=1280,900"]
    if os.environ.get("CI"):
        flags.append("--no-sandbox")  # CI runners can't give Chrome its sandbox
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        proc = subprocess.Popen(
            [find_chrome(), *flags, f"--user-data-dir={profile}", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            for _ in range(100):
                try:
                    targets = json.load(urllib.request.urlopen(f"http://127.0.0.1:{debug_port}/json"))
                    break
                except OSError:
                    time.sleep(0.2)
            else:
                raise SystemExit("Chrome didn't start")
            target = next(t for t in targets if t["type"] == "page")
            yield Page(target["webSocketDebuggerUrl"])
        finally:
            proc.terminate()
            proc.wait(10)


def wait_for(page: Page, expression: str, seconds: float, failure: str, step: float = 0.25):
    """Poll `expression` in the page until it's truthy; returns its value."""
    for _ in range(int(seconds / step)):
        value = page.eval(expression)
        if value:
            return value
        time.sleep(step)
    raise SystemExit(failure)


def capture(url: str, debug_port: int = 9333) -> None:
    """Draw the app at `url` and save it to demo/shell/."""
    with chrome(debug_port) as page:
        page.call("Page.navigate", url=url)
        wait_for(page, _READY, 120, "The main view never appeared: is setup finished?")
        time.sleep(3)  # the farm map and the prerequisites arrive just after
        # Gradio draws only what's showing: open the example lists and
        # answer one example, so the follow-up buttons and the two folded
        # panels exist too. build.py puts the page back to how it first looks.
        page.eval(_OPEN_EXAMPLES)
        time.sleep(1)
        page.eval(_OPEN_GROUPS)
        time.sleep(1)
        page.eval("document.querySelector('button.pf-example').click()")
        # What Gradio shows over the answer and the map while it works.
        pending = wait_for(page, _PENDING, 10, "Never saw Gradio's loading overlay", step=0.1)
        wait_for(page, _ANSWERED, 120,
                 "The example question was never answered: is its Gemma reply recorded?")
        time.sleep(1)
        snap = json.loads(page.eval(_SNAPSHOT))

    if SHELL.exists():
        shutil.rmtree(SHELL)
    (SHELL / "css").mkdir(parents=True)
    names = []
    for href in snap["css"]:
        name = Path(href.split("?")[0]).name
        data = urllib.request.urlopen(urljoin(url, href)).read()
        (SHELL / "css" / name).write_bytes(data)
        names.append(name)
    (SHELL / "page.html").write_text(snap["html"])
    (SHELL / "pending.html").write_text(pending)
    (SHELL / "stylesheets.json").write_text(json.dumps(names, indent=1))
    print(f"Saved the page and {len(names)} stylesheets to {SHELL.relative_to(REPO_ROOT)}/")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--url", default="http://127.0.0.1:7860/")
    p.add_argument("--port", type=int, default=9333, help="Chrome's debugging port")
    args = p.parse_args()
    capture(args.url, args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
