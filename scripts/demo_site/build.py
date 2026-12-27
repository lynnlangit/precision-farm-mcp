"""Build the static demo page (demo/site/index.html) from the captured app.

Takes the page capture.py saved from the running web app, removes Gradio's
own scripts (there is no server behind the demo), puts it back to how it
first looks, and adds demo.js, which replays the answers record.py saved.
The demo looks exactly like the app because it is the app's own HTML and
stylesheets. Nothing it loads comes from anywhere but demo/site.

    uv run --project web --with beautifulsoup4 python scripts/demo_site/build.py

Then open demo/site/index.html through a local web server (the answers are
fetched, which browsers don't allow from a file:// page):

    python3 -m http.server -d demo/site 8000
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from farm_host.examples import EXAMPLES_LABEL
from farm_host.farms import REPO_ROOT
from farm_web.compare import COMPARE_JS
from farm_web.proof import PROOF_JS
from farm_web.story import STORY_JS
from farm_web.view import NEW_SUBJECT_LABEL, empty_view

HERE = Path(__file__).parent
SHELL = REPO_ROOT / "demo" / "shell"
SITE = REPO_ROOT / "demo" / "site"
WEB_STATIC = REPO_ROOT / "web" / "src" / "farm_web" / "static"
REPO_URL = "https://github.com/lynnlangit/precision-farm-mcp"


def script_body(tag: str) -> str:
    """The code inside one of the app's inline <script> blocks, to ship as
    its own file: the same code the app runs."""
    return tag.strip().removeprefix("<script>").removesuffix("</script>").strip() + "\n"


def scrub(text: str) -> str:
    """No path from the computer the page was captured on; the farms'
    folders as a grower's own copy names them."""
    root = str(REPO_ROOT)
    text = text.replace(root + "/demo/.build/data/", "data/").replace("demo/.build/data/", "data/")
    text = text.replace(root + "/", "").replace(root, ".")
    return re.sub(r"/(Users|home)/[^/\s\"<]+/", "~/", text)


# What build.py and demo.js need from the app's page. Gradio draws these;
# if an upgrade or a layout change renames one, the build stops here with
# its name rather than publishing a demo that half works.
NEEDED = {
    "#pf-question textarea": "the question box",
    "#pf-ask": "the Ask button",
    ".pf-farm-picker label input": "the farm switch",
    "#pf-answer .prose": "the answer panel",
    "#pf-map .prose": "the map panel",
    "#pf-checks .prose": "the How we checked it panel",
    "#pf-numbers .prose": "the numbers panel",
    ".pf-details": "the column holding the two folded panels",
    ".pf-followups-group .pf-next": "a suggested next question button",
    "#pf-more": "the More button beside the suggested questions",
    "button.pf-example": "an example question button",
    ".pf-example-types > button.label-wrap": "the Example questions accordion",
    "#pf-answer > [data-testid=status-tracker]": "Gradio's loading overlay",
    "#pf-story .prose": "the season story page's slot",
    "#pf-compare .prose": "the \"Same question, two ways\" page's slot",
    ".pf-topbar": "the top bar",
}


def build() -> None:
    from bs4 import BeautifulSoup, Comment  # only the build needs it (uv run --with beautifulsoup4)

    soup = BeautifulSoup((SHELL / "page.html").read_text(), "html.parser")

    for selector, what in NEEDED.items():
        if soup.select_one(selector) is None:
            raise SystemExit(
                f"The captured page has no {what} ({selector}). The app's page changed: "
                "update scripts/demo_site/build.py and demo.js to match."
            )

    # No Gradio: its scripts, preloads and app manifest go, and the
    # stylesheets are served from css/.
    for tag in soup.find_all(["script", "noscript"]):
        tag.decompose()
    for link in soup.find_all("link"):
        rel = " ".join(link.get("rel") or [])
        if "stylesheet" in rel:
            link["href"] = "css/" + Path(link["href"].split("?")[0]).name
            link.attrs.pop("crossorigin", None)
        else:
            link.decompose()
    for comment in soup.find_all(string=lambda s: isinstance(s, Comment)):
        comment.extract()

    # The app's own hidden helpers (Clear, the map's question box and
    # button), the desktop icon offer and setup: nothing to do in a demo.
    for sel in ("#pf-clear", "#pf-map-pick", "#pf-map-go", "#pf-compare-go", ".pf-launcher",
                ".pf-setup-view"):
        for tag in soup.select(sel):
            tag.decompose()

    # Back to how the page first looks: example lists folded, no answer.
    for wrap in soup.select(".gr-accordion > button.label-wrap"):
        wrap["class"] = [c for c in wrap.get("class", []) if c != "open"]
        icon = wrap.select_one(".icon")
        if icon is not None:
            icon["style"] = "transform: rotate(90deg);"
        content = wrap.find_next_sibling(attrs={"data-testid": "accordion-content"})
        if content is not None:
            content["style"] = "display: none;"
    answer = soup.select_one("#pf-answer .prose")
    answer.clear()
    answer.append(BeautifulSoup(empty_view().answer_html, "html.parser"))
    soup.select_one("#pf-map .prose").clear()  # demo.js draws the farm's map
    followups = soup.select_one(".pf-followups-group")
    followups["id"] = "pf-followups"
    followups["style"] = "display: none;"
    details = soup.select_one(".pf-details")
    details["id"] = "pf-details"
    details["style"] = (details.get("style") or "") + " display: none;"
    for sel in ("#pf-checks .prose", "#pf-numbers .prose", "#pf-story .prose", "#pf-compare .prose"):
        soup.select_one(sel).clear()
    soup.select_one("#pf-question textarea").attrs.pop("autofocus", None)

    # The footer: what the app is, and where to get it, in place of the
    # Question flow page (a page of this computer's own questions).
    footer_text = soup.select_one(".pf-footer-text")
    if footer_text is not None:
        link = footer_text.select_one("a")
        if link is not None:
            link["href"] = REPO_URL
            link["target"] = "_blank"
            link.string = "Get Precision Farm"

    # A blunt bar above the top bar: this is a demo, the real app is there.
    topbar = soup.select_one(".pf-topbar")
    topbar.insert_before(
        BeautifulSoup(
            '<p class="pf-demo-note"><strong>This Page is a Recorded Demo:</strong> '
            f'<a href="{REPO_URL}" target="_blank" rel="noopener">Install the Full Application Here</a></p>',
            "html.parser",
        )
    )

    head = soup.head
    head.append(BeautifulSoup('<link rel="stylesheet" href="demo.css">', "html.parser"))
    head.append(BeautifulSoup('<script src="demo.js" defer></script>', "html.parser"))
    # The app's "watch it get checked" script, the same file the app inlines.
    head.append(BeautifulSoup('<script src="checking.js" defer></script>', "html.parser"))
    # The season story and "Same question, two ways" pages: the app's own
    # scripts that show and hide them; demo.js fills them from the answers.
    head.append(BeautifulSoup('<script src="story.js" defer></script>', "html.parser"))
    head.append(BeautifulSoup('<script src="proof.js" defer></script>', "html.parser"))
    head.append(BeautifulSoup('<script src="compare.js" defer></script>', "html.parser"))
    if soup.title is not None:
        soup.title.string = "Precision Farm demo"
    head.append(
        BeautifulSoup(
            '<meta name="description" content="Ask ten seasons of farm records a plain-English '
            'question; the answer is calculated from the records. A demo with recorded answers.">',
            "html.parser",
        )
    )

    # What demo.js needs from the app: the loading overlay, and the text
    # of the pieces it writes.
    pending = (SHELL / "pending.html").read_text() if (SHELL / "pending.html").exists() else ""
    page_data = {
        "pending": re.sub(r"<!---->", "", pending),
        "empty_answer": empty_view().answer_html,
        "new_subject": NEW_SUBJECT_LABEL,
        "examples_label": EXAMPLES_LABEL,
    }
    # "</" can't appear inside a script element; "<\/" reads the same as JSON.
    page_json = json.dumps(page_data).replace("</", "<\\/")
    head.append(
        BeautifulSoup(
            f'<script id="pf-demo-data" type="application/json">{page_json}</script>',
            "html.parser",
        )
    )

    (SITE / "css").mkdir(parents=True, exist_ok=True)
    for css in (SHELL / "css").glob("*.css"):
        shutil.copyfile(css, SITE / "css" / css.name)
    for name in ("demo.js", "demo.css"):
        shutil.copyfile(HERE / name, SITE / name)
    shutil.copyfile(WEB_STATIC / "checking.js", SITE / "checking.js")
    (SITE / "story.js").write_text(script_body(STORY_JS))
    (SITE / "proof.js").write_text(script_body(PROOF_JS))
    (SITE / "compare.js").write_text(script_body(COMPARE_JS))
    (SITE / ".nojekyll").write_text("")  # serve the files as they are
    (SITE / "index.html").write_text(scrub(str(soup)))
    print(f"Wrote {(SITE / 'index.html').relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    build()
