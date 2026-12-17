"""Gemma on its own: the farmer's question with no records, the way a
chatbot would answer it. Only for the web app's "Same question, two ways"
comparison, a teaching aid; it never reaches the grower's answer.

What it writes goes through the same checks as the narrator's sentence,
against the records the real answer used, so a grower can see which of its
numbers and causes their records don't back.
"""

from __future__ import annotations

import dataclasses

import ollama

from .narrator import DEFAULT_MODEL, NARRATION_SEED, failed_checks_for, grounding_payload_for
from .ollama_settings import KEEP_ALIVE, record

# Plain on purpose: no records, no rules, no hint that it will be checked.
UNAIDED_PROMPT = 'A farmer asked: "{question}"\n\nAnswer in at most three short sentences.'
UNAIDED_OPTIONS = {"temperature": 0.2, "seed": NARRATION_SEED, "num_predict": 200}


@dataclasses.dataclass(frozen=True)
class UnaidedOutcome:
    # What the model wrote; empty when it couldn't be reached.
    text: str
    reachable: bool
    # The checks it failed against the real answer's records, in the
    # narrator's order, and the numbers it used that the records don't have.
    failed_checks: tuple[str, ...] = ()
    ungrounded_numbers: tuple[float, ...] = ()


def ask_unaided(
    question: str,
    result_payload: dict,
    model: str = DEFAULT_MODEL,
    untrusted_paths: frozenset[str] = frozenset(),
) -> UnaidedOutcome:
    """Ask `model` the question alone, then check what it wrote against
    `result_payload` (the records the real answer was built from)."""
    try:
        response = ollama.chat(
            model=model,
            messages=[{"role": "user", "content": UNAIDED_PROMPT.format(question=question)}],
            options=dict(UNAIDED_OPTIONS),
            keep_alive=KEEP_ALIVE,
        )
        record("unaided", response)
    except (ConnectionError, ollama.ResponseError):
        return UnaidedOutcome(text="", reachable=False)
    text = " ".join((response.message.content or "").split())
    if not text:
        return UnaidedOutcome(text="", reachable=True)
    failed, grounding = failed_checks_for(
        text, grounding_payload_for(result_payload, untrusted_paths), question
    )
    return UnaidedOutcome(
        text=text,
        reachable=True,
        failed_checks=tuple(dict.fromkeys(failed)),
        ungrounded_numbers=tuple(sorted(grounding.ungrounded_numbers)),
    )
