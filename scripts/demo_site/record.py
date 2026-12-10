"""Answer the demo's questions through the web app's own path and save what
the app would show: answer_question on running MCP servers (Gemma parsing
and narrating, through gemma_replay), then farm_web.view and farm_web.farmmap
turning each result into the app's HTML. One JSON file per answer, in
demo/site/answers/, plus answers/index.json listing them. make.py runs this.

Which questions: every example question and "What can I ask?", on both
farms; then, with `explore`, up to that many more of what an answer lets you
click (its suggested next questions, the fields on its map, the years on its
season strip), breadth first.

Every question is asked as a first question (no follow-up context): every
question the page can send names its field and season in full, so the
context would only have helped Gemma read it.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import shutil
import tempfile
import time
from collections import deque
from dataclasses import dataclass, field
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


def answer_file(farm: str, question: str) -> str:
    return hashlib.sha1(f"{farm}\n{question}".encode()).hexdigest()[:16] + ".json"


def clicks(record: dict) -> list[str]:
    """Every question the page lets you ask from this answer."""
    asks = [html.unescape(q) for q in _DATA_ASK.findall(record["map"] + record["answer"])]
    return list(dict.fromkeys([*record["followups"], *asks]))


def scrub(text: str) -> str:
    """No folder from this computer on a public page; the farms' folders as
    a grower's own copy names them (data/synthetic/, not demo/.build/...)."""
    root = str(REPO_ROOT)
    text = text.replace(root + "/demo/.build/data/", "data/").replace("demo/.build/data/", "data/")
    return text.replace(root + "/", "").replace(root, ".")


class Recorder:
    def __init__(self, audit_path: Path):
        self.audit_log = AuditLog(audit_path)
        self.audit_env = {"FARM_AUDIT_LOG": str(audit_path)}
        self.pools: dict[str, ServerPool] = {}
        self._maps: dict[str, str] = {}

    def pool(self, farm_key: str) -> ServerPool:
        if farm_key not in self.pools:
            pool = ServerPool(env_overrides={**self.audit_env, **FARMS[farm_key].server_env()})
            pool.start()
            self.pools[farm_key] = pool
        return self.pools[farm_key]

    def farm_map(self, farm_key: str) -> str:
        """The whole farm, nothing picked: the page before the first answer."""
        if farm_key not in self._maps:
            data = self.pool(farm_key).run(lambda fleet: fetch_field_map(fleet))
            self._maps[farm_key] = scrub(map_card_html(data, None))
        return self._maps[farm_key]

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
            scrub(map_card_html(result.field_map, new_context))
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
            "map": map_html,
            "subject": context_label(new_context) if new_context else None,
            "ok": result.ok,
        }

    def close(self) -> None:
        for pool in self.pools.values():
            pool.close()


def roots() -> list[tuple[str, str]]:
    """The questions the page offers before any answer: the example
    questions and "What can I ask?", each on both farms (switching farms
    asks the same question again)."""
    questions = [q for _, qs in EXAMPLES for q in qs] + [CAPABILITY_QUESTION]
    return [(farm, q) for q in questions for farm in FARMS]


@dataclass
class Crawl:
    saved: int = 0
    refused: int = 0
    seconds: float = 0.0
    # (farm, question, why) for each question that couldn't be answered:
    # no recorded Gemma reply (replay mode), or an error.
    missing: list[tuple[str, str, str]] = field(default_factory=list)
    unexplored: int = 0  # questions an answer offers that weren't recorded
    roots: list[tuple[str, str]] = field(default_factory=list)


def crawl(replies, explore: int = 0, log=print) -> Crawl:
    """Answer the page's own questions (roots()) into ANSWERS (emptied
    first), then up to `explore` more that those answers let you click
    (next questions, fields on the map, years), breadth first, and write
    index.json. `replies` is the installed gemma_replay.Replies."""
    if ANSWERS.exists():
        shutil.rmtree(ANSWERS)
    for farm in FARMS:
        (ANSWERS / farm).mkdir(parents=True)
    stats = Crawl()
    start = time.monotonic()
    index: dict[str, dict[str, str]] = {farm: {} for farm in FARMS}
    with tempfile.TemporaryDirectory() as tmp:
        recorder = Recorder(Path(tmp) / "audit.jsonl")
        try:
            stats.roots = roots()
            queue = deque(stats.roots)
            seen = set(queue)
            limit = len(stats.roots) + explore
            while queue and stats.saved + len(stats.missing) < limit:
                farm, question = queue.popleft()
                before = len(replies.missing)
                t0 = time.monotonic()
                try:
                    record = recorder.ask(farm, question)
                except Exception as e:  # noqa: BLE001 -- reported, and the page says it isn't recorded
                    why = "no recorded Gemma reply" if len(replies.missing) > before else repr(e)
                    stats.missing.append((farm, question, why))
                    log(f"  missing ({why}): {farm} {question}")
                    continue
                if len(replies.missing) > before:  # a reply was missing but something caught it
                    stats.missing.append((farm, question, "no recorded Gemma reply"))
                    log(f"  missing (no recorded Gemma reply): {farm} {question}")
                    continue
                name = answer_file(farm, question)
                (ANSWERS / farm / name).write_text(json.dumps(record, ensure_ascii=False))
                index[farm][question] = name
                stats.saved += 1
                stats.refused += not record["ok"]
                mark = "ok" if record["ok"] else "refused"
                log(f"{stats.saved:5} {time.monotonic() - t0:5.1f}s {mark:7} {farm} {question}")
                for item in [*((farm, q) for q in clicks(record)),
                             *((f, question) for f in FARMS if f != farm)]:
                    if item not in seen:
                        seen.add(item)
                        queue.append(item)
            stats.unexplored = len(queue)
            manifest = {
                "built": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                "model": DEFAULT_MODEL,
                "answers": index,
                "empty_maps": {farm: recorder.farm_map(farm) for farm in FARMS},
            }
            (ANSWERS / "index.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False))
        finally:
            recorder.close()
    stats.seconds = time.monotonic() - start
    return stats
