"""The last step of a ledger: what the model wrote last and what followed."""

from __future__ import annotations

from itertools import takewhile

from ...calls import is_policy_call
from ...ports import TokenCounter
from ..fitting import fitted, searched_words
from ..history import PastOutput
from ..terms import words_of
from .scene import Scene, section


def last_step(
    counter: TokenCounter, scene: Scene, allowance: int, past: PastOutput = PastOutput.OUTSIDE_THINKING
) -> str:
    """Return what the model wrote last and what followed, with the documents cut down to ``allowance`` tokens."""
    entries = scene.view.entries
    since = list(takewhile(lambda entry: not is_policy_call(entry), reversed(entries)))

    if len(since) == len(entries):
        return ""

    last = entries[len(entries) - len(since) - 1 :]
    # The words to look for in the documents: those the step searched for, or else those of the open questions.
    asked = words_of(scene.state.questions[question].text for question in scene.open_questions())
    terms = searched_words(last) or asked

    return fitted(
        last, scene.view, scene.names, terms, allowance, counter, lambda lines: section("Last step", lines), past
    )
