"""Record answers for the static demo site (demo/site, served by GitHub Pages).

Asks questions through the web app's own path -- answer_question on running
MCP servers, Gemma parsing and narrating, then farm_web.view and
farm_web.farmmap turning the result into the exact HTML the app shows -- and
saves each answer as one JSON file. The demo page replays them.

Which questions: every example question on both farms, then, breadth first,
everything an answer lets you click (its suggested next questions, the
fields on its map, the years on its season strip, and the same question on
the other farm), until --max answers are recorded. A click the demo has no
answer for says so on the page.

Every question is asked as a first question (no follow-up context). Every
question the page can send is spelled out in full (field and season), so
the context would only have helped Gemma read it.

Needs Ollama with gemma3:4b and both example farms set up (the app's setup
page, or docs/DEVELOPER.md). From the repo root:

    uv run --project web python scripts/demo_site/record.py             # resume, up to --max
    uv run --project web python scripts/demo_site/record.py --fresh     # start over

Answers already recorded are kept, so an interrupted run resumes; --fresh
deletes them first. Audit entries go to a temporary file, not data/audit.jsonl.
Then build the page: scripts/demo_site/build.py.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import shutil
import tempfile
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

from farm_core.audit import AuditLog
from farm_host.cli import answer_question, fetch_field_map
from farm_host.examples import EXAMPLES
from farm_host.farms import FARMS, REPO_ROOT
from farm_host.followups import next_context, suggest_followups
from farm_host.server_pool import ServerPool
from farm_model.narrator import DEFAULT_MODEL
from farm_web.farmmap import map_card_html
from farm_web.view import (
    build_view,
    checks_panel_html,
    context_label,
    numbers_panel_html,
    with_farm,
    with_subject,
)

ANSWERS = REPO_ROOT / "demo" / "site" / "answers"
CAPABILITY_QUESTION = "What can I ask?"
_DATA_ASK = re.compile(r'data-ask="([^"]*)"')


def answer_file(farm: str, question: str) -> Path:
    digest = hashlib.sha1(f"{farm}\n{question}".encode()).hexdigest()[:16]
    return ANSWERS / farm / f"{digest}.json"


def clicks(record: dict) -> list[str]:
    """Every question the page lets you ask from this answer."""
    asks = [html.unescape(q) for q in _DATA_ASK.findall(record["map"] + record["answer"])]
    return list(dict.fromkeys([*record["followups"], *asks]))


def scrub(text: str) -> str:
    """No path from this computer goes on a public page."""
    for root in (str(REPO_ROOT) + "/", str(REPO_ROOT), str(Path.home())):
        text = text.replace(root, "")
    return text


class Recorder:
    def __init__(self, audit_path: Path):
        self.audit_log = AuditLog(audit_path)
        self.audit_env = {"FARM_AUDIT_LOG": str(audit_path), "UV_OFFLINE": "1"}
        self.pools: dict[str, ServerPool] = {}

    def pool(self, farm_key: str) -> ServerPool:
        if farm_key not in self.pools:
            pool = ServerPool(env_overrides={**self.audit_env, **FARMS[farm_key].server_env()})
            pool.start()
            self.pools[farm_key] = pool
        return self.pools[farm_key]

    def farm_map(self, farm_key: str) -> str:
        """The whole farm, nothing picked: the page before the first answer."""
        data = self.pool(farm_key).run(lambda fleet: fetch_field_map(fleet))
        return scrub(map_card_html(data, None))

    def ask(self, farm_key: str, question: str) -> dict:
        """One answer, built exactly as farm_web.app.make_ask builds it."""
        farm = FARMS[farm_key]
        server_env = {**self.audit_env, **farm.server_env()}
        result = self.pool(farm_key).run(
            lambda fleet: answer_question(
                question,
                self.audit_log,
                env_overrides=server_env,
                context=None,
                fleet=fleet,
                source="web",
                farm=farm.key,
                session_id="demo-recording",
            )
        )
        new_context = next_context(result, None)
        view = with_farm(with_subject(build_view(result), new_context), farm)
        map_html = (
            map_card_html(result.field_map, new_context)
            if result.field_map
            else self.farm_map(farm_key)
        )
        return {
            "farm": farm_key,
            "question": question,
            "answer": scrub(view.answer_html),
            "checks": scrub(checks_panel_html(view)),
            "numbers": scrub(numbers_panel_html(view)),
            "followups": suggest_followups(result),
            "map": scrub(map_html),
            "subject": context_label(new_context) if new_context else None,
            "ok": result.ok,
        }

    def close(self) -> None:
        for pool in self.pools.values():
            pool.close()


def roots(recorder: Recorder) -> list[tuple[str, str]]:
    """Both farms' example questions and "What can I ask?", then each field
    on their maps."""
    out = [(farm, q) for farm in FARMS for _, qs in EXAMPLES for q in qs]
    out += [(farm, CAPABILITY_QUESTION) for farm in FARMS]
    for farm in FARMS:
        empty = recorder.farm_map(farm)
        out += [(farm, html.unescape(q)) for q in _DATA_ASK.findall(empty)]
    return out


def write_manifest(recorder: Recorder) -> None:
    index: dict[str, dict[str, str]] = {farm: {} for farm in FARMS}
    for farm in FARMS:
        for path in sorted((ANSWERS / farm).glob("*.json")):
            record = json.loads(path.read_text())
            index[farm][record["question"]] = path.name
    manifest = {
        "recorded_at": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "model": DEFAULT_MODEL,
        "answers": index,
        "empty_maps": {farm: recorder.farm_map(farm) for farm in FARMS},
    }
    (ANSWERS / "index.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False))


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--max", type=int, default=400, help="stop after this many answers in all")
    p.add_argument("--fresh", action="store_true", help="delete recorded answers first")
    args = p.parse_args()
    if args.fresh and ANSWERS.exists():
        shutil.rmtree(ANSWERS)
    for farm in FARMS:
        (ANSWERS / farm).mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        recorder = Recorder(Path(tmp) / "audit.jsonl")
        try:
            queue = deque(roots(recorder))
            seen = set(queue)
            done = 0
            while queue and done < args.max:
                farm, question = queue.popleft()
                path = answer_file(farm, question)
                if path.exists():
                    record = json.loads(path.read_text())
                else:
                    start = time.monotonic()
                    try:
                        record = recorder.ask(farm, question)
                    except Exception as e:  # noqa: BLE001 -- skip it; the page says it isn't recorded
                        print(f"  skipped ({e}): {farm} {question}", flush=True)
                        continue
                    path.write_text(json.dumps(record, ensure_ascii=False))
                    took = time.monotonic() - start
                    mark = "ok" if record["ok"] else "refused"
                    print(f"{done + 1:4} {took:5.1f}s {mark:7} {farm} {question}", flush=True)
                done += 1
                other = [(f, question) for f in FARMS if f != farm]
                for item in [*((farm, q) for q in clicks(record)), *other]:
                    if item not in seen:
                        seen.add(item)
                        queue.append(item)
            print(f"{done} answers recorded; {len(queue)} more reachable but not recorded")
            write_manifest(recorder)
        finally:
            recorder.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
