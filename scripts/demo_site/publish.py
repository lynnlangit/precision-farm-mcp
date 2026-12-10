"""Put the built demo (demo/site/) in docs/ on the static-site branch, which
GitHub Pages serves (Settings > Pages > Deploy from a branch: static-site,
/docs). main never holds the built site; static-site holds nothing else.

    uv run --project web --with websockets --with beautifulsoup4 \\
        python scripts/demo_site/make.py --publish [--push]

or, on a site already built, `python3 scripts/demo_site/publish.py [--push]`.
Works in a temporary git worktree, so your checkout and branch don't change.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SITE = REPO_ROOT / "demo" / "site"
BRANCH = "static-site"
REMOTE = "origin"

BRANCH_README = """# The Precision Farm web demo, built

This branch holds only the built web demo, in `docs/`, which GitHub Pages
serves. Nothing here is edited by hand: it's made from `main` by
`scripts/demo_site/make.py --publish` (see `demo/README.md` on `main`).
For the app itself, use the `main` branch.
"""


def git(*args: str, cwd: Path = REPO_ROOT, check: bool = True) -> str:
    out = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if check and out.returncode:
        raise SystemExit(f"git {' '.join(args)} failed:\n{out.stderr.strip()}")
    return out.stdout.strip()


def _has(ref: str) -> bool:
    return subprocess.run(["git", "rev-parse", "--verify", "-q", ref], cwd=REPO_ROOT,
                          capture_output=True).returncode == 0


def publish(push: bool = False) -> None:
    if not (SITE / "answers" / "index.json").exists():
        raise SystemExit("No built demo in demo/site/: run make.py first")
    source = git("rev-parse", "--short", "HEAD")
    dirty = " (with uncommitted changes)" if git("status", "--porcelain", "--", "scripts", "web", "model",
                                                  "host", "core", "servers", "demo") else ""
    git("fetch", "-q", REMOTE, check=False)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "site"
        if _has(f"refs/heads/{BRANCH}"):
            git("worktree", "add", "-q", str(work), BRANCH)
            if _has(f"refs/remotes/{REMOTE}/{BRANCH}"):
                git("merge", "-q", "--ff-only", f"{REMOTE}/{BRANCH}", cwd=work, check=False)
        elif _has(f"refs/remotes/{REMOTE}/{BRANCH}"):
            git("worktree", "add", "-q", "-b", BRANCH, str(work), f"{REMOTE}/{BRANCH}")
        else:  # first time: a branch with no history from main
            git("worktree", "add", "-q", "--detach", str(work))
            git("checkout", "-q", "--orphan", BRANCH, cwd=work)
            git("rm", "-rqf", ".", cwd=work)
        try:
            docs = work / "docs"
            if docs.exists():
                shutil.rmtree(docs)
            shutil.copytree(SITE, docs)
            (work / "README.md").write_text(BRANCH_README)
            git("add", "-A", ".", cwd=work)
            if not git("status", "--porcelain", cwd=work):
                print(f"{BRANCH} already has this demo; nothing to publish")
            else:
                git("commit", "-q", "-m", f"Demo built from main {source}{dirty}", cwd=work)
                print(f"Committed the demo to {BRANCH}: {git('log', '--oneline', '-1', cwd=work)}")
            if push:
                git("push", "-q", REMOTE, f"{BRANCH}:{BRANCH}", cwd=work)
                print(f"Pushed {BRANCH} to {REMOTE}")
            else:
                print(f"Not pushed: git push {REMOTE} {BRANCH}")
        finally:
            git("worktree", "remove", "--force", str(work), check=False)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--push", action="store_true", help=f"push {BRANCH} to {REMOTE} afterwards")
    publish(p.parse_args().push)
