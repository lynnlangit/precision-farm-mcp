"""Gemma's replies, recorded once and played back, so the demo can be rebuilt
by running the real app without Ollama (on a laptop or in CI).

install() replaces the ollama package's functions the app calls, in this
process only:

- ollama.chat: looked up by its exact request (model, messages, format,
  options). In "record" mode a request that isn't there yet goes to the real
  Ollama and its reply is kept; in "replay" mode it raises NotRecorded, so
  an answer is never quietly built from a missing reply.
- ollama.generate (warming the model up): does nothing.
- ollama.Client.list / .pull: say gemma3:4b is pulled (replay mode only), so
  the app's setup and prerequisite checks pass as they do on a set-up laptop.

The replies live in demo/gemma-replies.jsonl, one per line, sorted, so a
change to a prompt shows in a diff as the lines that changed. save() writes
the file; with prune=True it keeps only the replies used since install().

A request is keyed after replacing what changes from run to run but not
the meaning: timestamps (when the farm's snapshot was built) and the
folders the farms were read from.
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
import time
from pathlib import Path

import ollama

from farm_host.farms import REPO_ROOT

REPLIES = REPO_ROOT / "demo" / "gemma-replies.jsonl"

_TIMESTAMP = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)?")
# Everything a reply needs for the app to use it: its text, and the
# timings the app logs.
_KEEP = (
    "model", "done", "done_reason", "total_duration", "load_duration",
    "prompt_eval_count", "prompt_eval_duration", "eval_count", "eval_duration",
)


class NotRecorded(Exception):
    """Replay mode met a request with no recorded reply. Deliberately not a
    ConnectionError or ollama.ResponseError, which the app turns into a
    polite "the model isn't running" answer."""


def _normalize(text: str, roots: tuple[str, ...]) -> str:
    text = _TIMESTAMP.sub("<time>", text)
    for root in roots:
        text = text.replace(root, "<farm-folder>")
    return text


class Replies:
    def __init__(
        self,
        path: Path = REPLIES,
        mode: str = "replay",
        farm_roots: tuple[str, ...] = (),
        delay: float = 0.0,
    ):
        if mode not in ("replay", "record"):
            raise ValueError(mode)
        self.path = path
        self.mode = mode
        self.delay = delay  # seconds a played-back reply takes, as Gemma would
        # Longest first, so a folder inside another is replaced whole.
        self.roots = tuple(sorted({*farm_roots, str(REPO_ROOT)}, key=len, reverse=True))
        self.replies: dict[str, dict] = {}
        if path.exists():
            for line in path.read_text().splitlines():
                if line.strip():
                    entry = json.loads(line)
                    self.replies[entry["key"]] = entry
        self.used: set[str] = set()
        self.missing: list[str] = []  # keys asked for in replay mode, not found
        self.recorded = 0
        self._lock = threading.Lock()
        self._real_chat = ollama.chat

    def key(self, model, messages, format=None, options=None) -> str:
        request = {
            "model": model,
            "messages": [
                {"role": m["role"], "content": _normalize(m["content"], self.roots)} for m in messages
            ],
            "format": format,
            "options": options or {},
        }
        blob = json.dumps(request, sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha256(blob.encode()).hexdigest()[:24]

    def chat(self, model=None, messages=None, format=None, options=None, **_ignored):
        key = self.key(model, messages or [], format, options)
        with self._lock:
            entry = self.replies.get(key)
            self.used.add(key)
        if entry is None:
            if self.mode == "replay":
                with self._lock:
                    self.missing.append(key)
                raise NotRecorded(f"no recorded Gemma reply for request {key}")
            response = self._real_chat(
                model=model, messages=messages, format=format, options=options, **_ignored
            )
            dump = response.model_dump(mode="json", exclude_none=True)
            entry = {"key": key, **{k: dump[k] for k in _KEEP if k in dump},
                     "message": {"role": "assistant", "content": response.message.content or ""}}
            with self._lock:
                self.replies[key] = entry
                self.recorded += 1
        elif self.delay:
            time.sleep(self.delay)
        fields = {k: v for k, v in entry.items() if k != "key"}
        return ollama.ChatResponse.model_validate(fields)

    def save(self, prune: bool = False) -> int:
        """Write the replies (only the ones used, with prune). Returns how many."""
        with self._lock:
            keep = {k: v for k, v in self.replies.items() if not prune or k in self.used}
        lines = [json.dumps(keep[k], ensure_ascii=False, sort_keys=True) for k in sorted(keep)]
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("".join(line + "\n" for line in lines))
        return len(lines)


_PULLED = ollama.ListResponse(models=[ollama.ListResponse.Model(model="gemma3:4b")])


def install(
    mode: str = "replay",
    path: Path = REPLIES,
    farm_roots: tuple[str, ...] = (),
    delay: float = 0.0,
) -> Replies:
    """Route this process's Ollama calls through recorded replies."""
    replies = Replies(path, mode, farm_roots, delay)
    ollama.chat = replies.chat
    ollama.generate = lambda *a, **k: None
    if mode == "replay":
        ollama.Client.list = lambda self, *a, **k: _PULLED
        ollama.Client.pull = lambda self, *a, **k: iter(())
    return replies
