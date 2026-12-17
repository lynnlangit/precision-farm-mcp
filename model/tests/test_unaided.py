"""Gemma alone, for "Same question, two ways": asked the question with no
records, then held to the same checks as the narrator. Model-free:
ollama.chat is replaced by a stand-in that returns fixed text."""

from __future__ import annotations

import types

import ollama

import farm_model.unaided as unaided
from farm_model.unaided import UNAIDED_PROMPT, ask_unaided
from test_withheld_sentence import EAST_80

QUESTION = "Was East 80 a bad field or just a bad year?"
GUESS = (
    "East 80 most likely had a bad year. North Dakota's 2021 drought cut corn yields to "
    "about 140 bu/ac, so the field lost money that year because of the dry weather."
)


def _chat(reply: str, seen: list):
    def chat(model, messages, options=None, **kw):
        seen.append(messages)
        return types.SimpleNamespace(message=types.SimpleNamespace(content=reply))
    return chat


def test_asks_the_question_alone_and_checks_what_it_wrote(monkeypatch):
    seen: list = []
    monkeypatch.setattr(unaided.ollama, "chat", _chat(GUESS, seen))
    out = ask_unaided(QUESTION, EAST_80)
    # Only the question went to the model: no records, no numbers.
    assert seen[0][0]["content"] == UNAIDED_PROMPT.format(question=QUESTION)
    assert "68.19" not in seen[0][0]["content"]
    assert out.reachable and out.text == GUESS
    assert "ungrounded" in out.failed_checks
    assert "unsupported_cause" in out.failed_checks
    # 140 bu/ac is nowhere in East 80's records. (2021 passes: years sit
    # within the number check's rounding tolerance of 2020.)
    assert set(out.ungrounded_numbers) == {140.0}


def test_a_careful_answer_can_pass(monkeypatch):
    monkeypatch.setattr(unaided.ollama, "chat", _chat("I don't have your records.", []))
    out = ask_unaided(QUESTION, EAST_80)
    assert out.failed_checks == () and out.ungrounded_numbers == ()


def test_unreachable_model(monkeypatch):
    def down(**kw):
        raise ConnectionError("no ollama")
    monkeypatch.setattr(unaided.ollama, "chat", down)
    out = ask_unaided(QUESTION, EAST_80)
    assert not out.reachable and out.text == ""
    assert issubclass(ollama.ResponseError, Exception)
