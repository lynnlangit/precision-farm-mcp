"""Use the built demo in headless Chrome the way a visitor would, and fail
if any of it doesn't work: an example question, the farm switch, a field on
the map, a suggested next question, "New subject", the example lists, and a
typed question the demo has no answer to. make.py runs it after building.

demo.js leans on how Gradio draws the app (its buttons, accordions and
radio labels); this is what notices if a Gradio upgrade changes that.

    uv run --project web --with websockets python scripts/demo_site/smoke.py
"""

from __future__ import annotations

import functools
import http.server
import json
import socket
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from capture import Page, chrome, wait_for  # noqa: E402
from farm_host.farms import REPO_ROOT  # noqa: E402

SITE = REPO_ROOT / "demo" / "site"
_IDLE = "!document.querySelector('#pf-ask').disabled"


def _port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def _js(page: Page, expression: str):
    return page.eval(expression)


def _answer(page: Page) -> str:
    return _js(page, "document.querySelector('#pf-answer .prose').innerHTML")


def _asked(page: Page, click: str, what: str, expect_question: str | None = None) -> str:
    """Run `click`, wait for the answer to change and the page to unlock."""
    before = _answer(page)
    _js(page, click)
    wait_for(
        page,
        f"{_IDLE} && document.querySelector('#pf-answer .prose').innerHTML !== {json.dumps(before)}",
        15,
        f"{what}: no answer appeared",
    )
    box = _js(page, "document.querySelector('#pf-question textarea').value")
    if expect_question is not None and box != expect_question:
        raise SystemExit(f"{what}: the question box says {box!r}, not {expect_question!r}")
    return _answer(page)


def smoke(site: Path = SITE) -> None:
    port = _port()
    handler = functools.partial(_Quiet, directory=str(site))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with chrome(_port()) as page:
            page.call("Runtime.enable")
            page.call("Page.navigate", url=f"http://127.0.0.1:{port}/")
            wait_for(page, "!!document.querySelector('#pf-map .pf-map-svg')", 20,
                     "The farm map never appeared (answers/index.json not loaded?)")
            if _js(page, "document.querySelectorAll('#pf-map .pf-demo-off').length"):
                raise SystemExit("A field on the farm map has no recorded answer")

            # An example question.
            first = _js(page, "document.querySelector('button.pf-example').textContent.trim()")
            html = _asked(page, "document.querySelector('button.pf-example').click()",
                          "An example question", first)
            if "pf-lead" not in html or 'data-farm="farm1a"' not in html:
                raise SystemExit("The first example didn't show Farm 1A's calculated answer")
            # The proof opens in the picture's place, with the two folded panels.
            seen = "getComputedStyle(document.querySelector('%s')).display"
            if _js(page, seen % "#pf-details") != "none" or _js(page, seen % ".pf-proof") != "none":
                raise SystemExit("The proof was showing before anyone asked for it")
            _js(page, "document.querySelector('.pf-proof-btn').click()")
            if _js(page, seen % "#pf-details") == "none" or _js(page, seen % ".pf-proof") == "none":
                raise SystemExit("Show me the proof didn't open the proof and the two folded panels")
            # "More" shows the example questions again.
            _js(page, "document.querySelector('#pf-more').click()")
            if _js(page, "[...document.querySelectorAll('.pf-example-types')]"
                         ".every(e => getComputedStyle(e).display === 'none')"):
                raise SystemExit("More didn't show the example questions")
            if not _js(page, "document.querySelectorAll('#pf-followups .pf-next').length"):
                raise SystemExit("No suggested next questions under the answer")

            # The season story and "Same question, two ways" open over the answer
            # and close again ("Back to the answer").
            for link, box, shown, back, what in (
                (".pf-story-link", "#pf-story", "pf-story-show", ".pf-story-back", "The season story"),
                (".pf-compare-link", "#pf-compare", "pf-cmp-show", ".pf-compare-back",
                 "Same question, two ways"),
            ):
                if not _js(page, f"!!document.querySelector('#pf-answer {link}')"):
                    raise SystemExit(f"{what}: the first example's answer has no link to it")
                _js(page, f"document.querySelector('#pf-answer {link}').click()")
                wait_for(page, f"document.querySelector('{box}').classList.contains('{shown}')",
                         5, f"{what} didn't open")
                _js(page, f"document.querySelector('{back}').click()")
                wait_for(page, f"!document.querySelector('{box}').classList.contains('{shown}')",
                         5, f"{what} didn't close")

            # Every map button (fields, years in the picture) has an answer.
            off = _js(page, "[...document.querySelectorAll('#pf-map [data-ask].pf-demo-off, "
                            "#pf-answer [data-ask].pf-demo-off')].map(e => e.getAttribute('data-ask'))")
            if off:
                raise SystemExit("Map buttons with no recorded answer:\n" + "\n".join(off))

            # The same question on the other farm.
            html = _asked(
                page,
                "[...document.querySelectorAll('.pf-farm-picker label')]"
                ".find(l => l.querySelector('input').value === 'farm1b').click()",
                "The farm switch", first,
            )
            if 'data-farm="farm1b"' not in html:
                raise SystemExit("Switching farms didn't show Farm 1B's answer")

            # A field on the map (an SVG group: dispatch the click).
            field_q = _js(page, "document.querySelector('#pf-map .pf-map-field').getAttribute('data-ask')")
            _asked(page, "document.querySelector('#pf-map .pf-map-field')"
                         ".dispatchEvent(new MouseEvent('click', {bubbles: true}))",
                   "A field on the map", field_q)

            # A suggested next question.
            next_q = _js(page, "document.querySelector('#pf-followups .pf-next')?.textContent.trim()")
            if next_q:
                _asked(page, "document.querySelector('#pf-followups .pf-next').click()",
                       "A suggested next question", next_q)

            # New subject: back to how the page first looks.
            _js(page, "document.querySelector('.pf-newsub')?.click()")
            wait_for(page, "document.querySelector('#pf-question textarea').value === '' && "
                           "!!document.querySelector('#pf-answer .pf-answer-empty')",
                     5, "New subject didn't clear the page")

            # The example lists open and close.
            _js(page, "document.querySelector('.pf-example-types > button.label-wrap').click()")
            shown = _js(page, "document.querySelector('.pf-example-types > "
                              "[data-testid=accordion-content]').style.display")
            if shown != "block":
                raise SystemExit("The example questions list didn't open")

            # A typed question the demo has no answer to says so.
            html = _asked(
                page,
                "(() => { const b = document.querySelector('#pf-question textarea');"
                " b.value = 'What will wheat pay in 2030?';"
                " document.querySelector('#pf-ask').click(); })()",
                "A typed question",
            )
            if "no recorded answer" not in html:
                raise SystemExit("A question the demo can't answer didn't say so")

            # Farm 2 (Johnson Farm): its own example list replaces Farm 1's.
            # (An empty question box first, so switching farms doesn't ask again.)
            _js(page, "document.querySelector('#pf-question textarea').value = ''")
            _js(page, "[...document.querySelectorAll('.pf-farm-picker label')]"
                      ".find(l => l.querySelector('input').value === 'johnson').click()")
            shown = _js(page, "[...document.querySelectorAll('.pf-example-types')]"
                              ".filter(e => getComputedStyle(e).display !== 'none')"
                              ".map(e => e.className)")
            if len(shown) != 1 or "pf-examples-johnson" not in shown[0]:
                raise SystemExit(f"Farm 2 didn't show only its own example list: {shown}")
            hint = _js(page, "document.querySelector('#pf-question textarea').placeholder")
            if "Tree Claim" not in hint:
                raise SystemExit(f"Farm 2's question box hint names another farm's field: {hint!r}")
            johnson_q = _js(page, "document.querySelector('.pf-examples-johnson button.pf-example')"
                                  ".textContent.trim()")
            html = _asked(page, "document.querySelector('.pf-examples-johnson button.pf-example').click()",
                          "A Farm 2 example question", johnson_q)
            if 'data-farm="johnson"' not in html:
                raise SystemExit("Farm 2's first example didn't show Farm 2's answer")

            if page.errors:
                raise SystemExit("The page had errors:\n" + "\n".join(page.errors))
    finally:
        server.shutdown()
    print("Smoke test passed: examples, the proof, More, season story, Gemma alone, farm switch, map, next questions, "
          "New subject, typing, Farm 2 examples")


if __name__ == "__main__":
    smoke()
