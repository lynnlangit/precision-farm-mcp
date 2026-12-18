"""Build the web demo (demo/site/) from the app as it is now, in one command.

    uv run --project web --with websockets --with beautifulsoup4 \\
        python scripts/demo_site/make.py [--record] [--serve]

It runs the real app -- the same answer path, checks and page -- with
Gemma's replies played back from demo/gemma-replies.jsonl, so it needs no
Ollama and gives the same answers every time:

1. installs the app's tools (as its setup page does) and makes the demo's
   own copy of both example farms in demo/.build/ (never touching data/);
2. answers every question the demo offers (record.py) into demo/site/answers/;
3. starts the app (serve.py) and saves its page as Chrome draws it (capture.py);
4. builds demo/site/index.html from that page (build.py);
5. clicks through the built demo in headless Chrome (smoke.py);
6. says what it couldn't answer.

After a change to the app's look or wording, run it as it is: nothing new
is needed from Gemma. After a change to what Gemma is asked (a prompt, a
payload, a new example question), the report lists the questions with no
recorded reply; run it again with --record (Ollama and gemma3:4b running)
to ask Gemma just those, then commit demo/gemma-replies.jsonl. With
--publish it then puts the site in docs/ on the static-site branch, which
GitHub Pages serves (publish.py); add --push to push that branch.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

import build  # noqa: E402
import demo_env  # noqa: E402
import gemma_replay  # noqa: E402
import record  # noqa: E402
from farm_host.examples import EXAMPLES_BY_FARM, all_example_questions  # noqa: E402
from farm_host.farms import REPO_ROOT  # noqa: E402

REPORT = demo_env.BUILD / "report.md"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def capture_page() -> None:
    """Start the app on a spare port, save its drawn page, stop it."""
    import capture

    port = free_port()
    with tempfile.TemporaryDirectory() as tmp:
        app = subprocess.Popen(
            [sys.executable, str(HERE / "serve.py"), "--port", str(port), "--no-browser",
             "--audit-log", str(Path(tmp) / "audit.jsonl")],
            cwd=REPO_ROOT,
            start_new_session=True,  # so stopping it stops its lookup servers too
        )
        try:
            url = f"http://127.0.0.1:{port}/"
            for _ in range(240):
                if app.poll() is not None:
                    raise SystemExit("The app stopped before it opened")
                try:
                    urllib.request.urlopen(url, timeout=2)
                    break
                except OSError:
                    time.sleep(0.5)
            else:
                raise SystemExit("The app never opened")
            capture.capture(url, debug_port=free_port())
        finally:
            os.killpg(app.pid, signal.SIGTERM)
            try:
                app.wait(20)
            except subprocess.TimeoutExpired:
                os.killpg(app.pid, signal.SIGKILL)


def report(crawl: record.Crawl, replies: gemma_replay.Replies, mode: str) -> tuple[str, list]:
    examples = set(all_example_questions()) | {record.CAPABILITY_QUESTION}
    missing_examples = [(f, q, why) for f, q, why in crawl.missing if q in examples]
    refused_examples = []
    index = json.loads((record.ANSWERS / "index.json").read_text())["answers"]
    for farm, answers in index.items():
        for q, name in answers.items():
            # A farm's own examples only: another farm's field asked here is
            # refused by design (it isn't in these records).
            own = {q for _, qs in EXAMPLES_BY_FARM.get(farm, EXAMPLES_BY_FARM["farm1a"]) for q in qs}
            if q in own and q != record.CAPABILITY_QUESTION:
                rec = json.loads((record.ANSWERS / farm / name).read_text())
                if not rec["ok"] and "pf-resolved" not in rec["answer"]:
                    # Refused before it knew what was asked (Gemma's reading
                    # didn't validate), as opposed to a lookup that honestly
                    # found nothing, like "north eighty" on the clean farm.
                    refused_examples.append((farm, q))
    lines = [
        "## Web demo build",
        "",
        f"- **{crawl.saved}** answers saved ({crawl.refused} of them refusals) "
        f"in {crawl.seconds / 60:.1f} min, Gemma replies {mode}ed"
        + (f", {replies.recorded} new from Gemma" if mode == "record" else ""),
        f"- **{len(crawl.missing)}** questions couldn't be answered"
        + (f", **{len(missing_examples)} of them example questions**" if missing_examples else ""),
        f"- {crawl.unexplored} suggested next questions aren't recorded "
        "(shown faded; `--explore N` records them)",
        "",
    ]
    if crawl.missing:
        lines += [
            "Questions with no answer (the demo says it has none). If the reason is",
            "\"no recorded Gemma reply\", run make.py with `--record` and commit",
            "`demo/gemma-replies.jsonl`:",
            "",
            *(f"- {farm}: {q} ({why})" for farm, q, why in crawl.missing[:60]),
            *([f"- ... and {len(crawl.missing) - 60} more"] if len(crawl.missing) > 60 else []),
            "",
        ]
    if refused_examples:
        lines += [
            "Example questions the app couldn't read (it refused before any lookup; "
            "likely a bug in the app or a prompt, not the demo):",
            "",
            *(f"- {farm}: {q}" for farm, q in refused_examples),
            "",
        ]
    return "\n".join(lines), missing_examples


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--record", action="store_true",
                   help="ask the real Gemma for any reply not recorded yet (needs Ollama)")
    p.add_argument("--prune", action="store_true",
                   help="drop recorded replies this build didn't use")
    p.add_argument("--explore", type=int, default=0, metavar="N",
                   help="also record up to N of the suggested next questions under the "
                        "answers (default 0; every map button is always recorded)")
    p.add_argument("--fresh-farms", action="store_true", help="remake the demo's farms")
    p.add_argument("--no-capture", action="store_true",
                   help="reuse the last capture of the page (demo/shell/)")
    p.add_argument("--no-smoke", action="store_true", help="don't try the built demo in Chrome")
    p.add_argument("--strict", action="store_true",
                   help="fail if an example question has no answer")
    p.add_argument("--publish", action="store_true",
                   help="put the built demo in docs/ on the static-site branch (publish.py)")
    p.add_argument("--push", action="store_true", help="with --publish, push static-site too")
    p.add_argument("--serve", type=int, nargs="?", const=8000, metavar="PORT",
                   help="afterwards, serve demo/site at http://127.0.0.1:PORT/")
    args = p.parse_args(argv)
    mode = "record" if args.record else "replay"

    print("1. Tools and farms")
    demo_env.sync_tools()
    demo_env.prepare_farms(fresh=args.fresh_farms)
    demo_env.use_demo_farms()

    print(f"2. Answers (Gemma {mode}ed)")
    replies = gemma_replay.install(mode, farm_roots=demo_env.farm_roots())
    try:
        crawl = record.crawl(replies, explore=args.explore)
    finally:
        if args.record or args.prune:
            kept = replies.save(prune=args.prune)
            print(f"   {kept} Gemma replies in {gemma_replay.REPLIES.relative_to(REPO_ROOT)}")

    if args.no_capture:
        if not (build.SHELL / "page.html").exists():
            raise SystemExit("--no-capture, but there's no earlier capture in demo/shell/")
        print("3. Page: reusing demo/shell/")
    else:
        print("3. Page, as the browser draws it")
        capture_page()

    print("4. Site")
    build.build()

    if not args.no_smoke:
        print("5. Trying the demo in a browser")
        import smoke

        smoke.smoke()

    text, missing_examples = report(crawl, replies, mode)
    REPORT.write_text(text + "\n")
    print("\n" + text)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a") as f:
            f.write(text + "\n")
    if args.strict and missing_examples:
        print("Failing: example questions have no answer (see above).")
        return 1
    if args.publish:
        if missing_examples:
            print("Not publishing: example questions have no answer (see above).")
            return 1
        import publish

        publish.publish(push=args.push)
    if args.serve:
        print(f"Serving the demo at http://127.0.0.1:{args.serve}/ (Ctrl+C to stop)")
        subprocess.run([sys.executable, "-m", "http.server", "-d", str(build.SITE),
                        "-b", "127.0.0.1", str(args.serve)])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
