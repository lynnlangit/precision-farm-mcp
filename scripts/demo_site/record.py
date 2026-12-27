"""Answer the demo's questions through the web app's own path and save what
the app would show: answer_question on running MCP servers (Gemma parsing
and narrating, through gemma_replay), then farm_web.view and farm_web.farmmap
turning each result into the app's HTML. One JSON file per answer, in
demo/site/answers/, plus answers/index.json listing them. make.py runs this.

Which questions: every example question and "What can I ask?", and every
field on the farm map, on both farms; then everything the map buttons on
those answers ask (each field, each year in the picture), and on the
map buttons of those answers, until there's nothing new: a fixed set, since
a map button asks a templated question (farm_host.followups.map_question).
An answer whose picture has no years to click (a seed cost, a rain total)
still has the same question recorded for each of the field's other seasons:
it's the likeliest thing to type or be offered next.
Each question is also answered on the other farm, as the farm switch asks
it again. With `explore`, up to that many of the suggested next questions
too, breadth first.

Each answer also saves its season story page (farm_web.story, drawn by
code, no Gemma), and each example question its "Same question, two ways"
page (farm_web.compare): one more Gemma reply, Gemma asked the question
with no records. Other answers have no comparison, and the demo hides
their link to it.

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
from farm_host.examples import all_example_questions
from farm_host.farms import FARMS, REPO_ROOT
from farm_host.followups import next_context, suggest_followups
from farm_host.server_pool import ServerPool
from farm_model.narrator import DEFAULT_MODEL
from farm_model.unaided import ask_unaided
from farm_web.compare import compare_html
from farm_web.farmmap import map_card_html, season_question
from farm_web.story import story_html
from farm_web.view import (
    CHECKS,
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


def map_clicks(record: dict) -> list[str]:
    """The questions this answer's map buttons ask: each field on the map and
    each year in the picture (farm_host.followups.map_question)."""
    asks = [html.unescape(q) for q in _DATA_ASK.findall(record["map"] + record["answer"])]
    return list(dict.fromkeys(asks))


def other_seasons(field_map: dict | None, context) -> list[str]:
    """The same kind of question about each season of the field on the map."""
    selected = (field_map or {}).get("selected") or {}
    return [season_question(selected["name"], s["season"], context)
            for s in selected.get("seasons", [])]


def clicks(record: dict) -> list[str]:
    """Every question the page lets you ask from this answer."""
    return list(dict.fromkeys([*record["followups"], *map_clicks(record)]))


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

    def ask(self, farm_key: str, question: str, compare: bool = False) -> dict:
        """One answer, built exactly as farm_web.app.make_ask builds it,
        with its season story and (with `compare`) its "Same question, two
        ways" page, as the app's story_view and compare_view show them."""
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
        query = result.query if result.ok else None
        story = story_html(
            result.field_map,
            highlight=getattr(query, "season", None),
            farm_name=farm.name,
            key=answer_file(farm_key, question).removesuffix(".json"),
        )
        comparison = ""
        if compare and result.ok and result.narration is not None and result.payload:
            comparison = compare_html(question, result, ask_unaided(question, result.payload), CHECKS)
        return {
            "farm": farm_key,
            "question": question,
            "answer": scrub(view.answer_html),
            "checks": scrub(checks_panel_html(view)),
            "numbers": scrub(numbers_panel_html(view)),
            "followups": suggest_followups(result),
            "map": map_html,
            "story": scrub(story),
            "compare": scrub(comparison),
            "subject": context_label(new_context) if new_context else None,
            "ok": result.ok,
            "seasons": other_seasons(result.field_map, new_context),
        }

    def close(self) -> None:
        for pool in self.pools.values():
            pool.close()


def example_questions() -> set[str]:
    """The questions whose answers also get "Same question, two ways"."""
    return set(all_example_questions())


def roots() -> list[tuple[str, str]]:
    """The questions the page offers before any answer: the example
    questions (every farm's) and "What can I ask?", each on every farm
    (switching farms asks the same question again)."""
    questions = all_example_questions() + [CAPABILITY_QUESTION]
    return [(farm, q) for q in questions for farm in FARMS]


@dataclass
class Crawl:
    saved: int = 0
    refused: int = 0
    seconds: float = 0.0
    # (farm, question, why) for each question that couldn't be answered:
    # no recorded Gemma reply (replay mode), or an error.
    missing: list[tuple[str, str, str]] = field(default_factory=list)
    unexplored: int = 0  # suggested next questions that weren't recorded
    roots: list[tuple[str, str]] = field(default_factory=list)


def crawl(replies, explore: int = 0, log=print, cap: int = 3000) -> Crawl:
    """Answer the page's own questions and everything its map buttons ask
    (see the module docstring) into ANSWERS (emptied first), plus up to
    `explore` suggested next questions, and write index.json. `replies` is
    the installed gemma_replay.Replies."""
    if ANSWERS.exists():
        shutil.rmtree(ANSWERS)
    for farm in FARMS:
        (ANSWERS / farm).mkdir(parents=True)
    stats = Crawl()
    start = time.monotonic()
    index: dict[str, dict[str, str]] = {farm: {} for farm in FARMS}
    with tempfile.TemporaryDirectory() as tmp:
        recorder = Recorder(Path(tmp) / "audit.jsonl")
        examples = example_questions()
        try:
            stats.roots = roots() + [
                (farm, html.unescape(q)) for farm in FARMS
                for q in _DATA_ASK.findall(recorder.farm_map(farm))
            ]
            # Map buttons and the farm switch: always followed, to the end.
            queue = deque(dict.fromkeys(stats.roots))
            # Suggested next questions: only with `explore`.
            extra: deque[tuple[str, str]] = deque()
            # Separately: a suggested next question that's also a map button
            # must still be followed as a map button.
            seen = {"map": set(queue), "extra": set()}
            while queue or (extra and explore > 0):
                if queue:
                    farm, question = queue.popleft()
                else:
                    farm, question = extra.popleft()
                    if (farm, question) in seen["map"]:
                        continue  # asked (or queued) as a map button
                    explore -= 1
                if stats.saved + len(stats.missing) >= cap:
                    raise SystemExit(f"Over {cap} answers: is a map button asking something new every time?")
                before = len(replies.missing)
                t0 = time.monotonic()
                try:
                    record = recorder.ask(farm, question, compare=question in examples)
                except Exception as e:  # noqa: BLE001 -- reported, and the page says it isn't recorded
                    why = "no recorded Gemma reply" if len(replies.missing) > before else repr(e)
                    stats.missing.append((farm, question, why))
                    log(f"  missing ({why}): {farm} {question}")
                    continue
                if len(replies.missing) > before:  # a reply was missing but something caught it
                    stats.missing.append((farm, question, "no recorded Gemma reply"))
                    log(f"  missing (no recorded Gemma reply): {farm} {question}")
                    continue
                seasons = record.pop("seasons")  # only for this crawl, not for the page
                name = answer_file(farm, question)
                (ANSWERS / farm / name).write_text(json.dumps(record, ensure_ascii=False))
                index[farm][question] = name
                stats.saved += 1
                stats.refused += not record["ok"]
                mark = "ok" if record["ok"] else "refused"
                log(f"{stats.saved:5} {time.monotonic() - t0:5.1f}s {mark:7} {farm} {question}")
                for kind, target, items in (
                    ("map", queue, [*((farm, q) for q in [*map_clicks(record), *seasons]),
                                    *((f, question) for f in FARMS if f != farm)]),
                    ("extra", extra, [(farm, q) for q in record["followups"]]),
                ):
                    for item in items:
                        if item not in seen[kind]:
                            seen[kind].add(item)
                            target.append(item)
            stats.unexplored = len([i for i in extra if i not in seen["map"]])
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
