"""The last step of a ledger: what the model wrote last and what followed."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from itertools import takewhile
from typing import cast

from ...calls import is_policy_call
from ...contract import (
    Entry,
    OpType,
)
from ..excerpt import excerpt, shares
from ..history import document_text, step_lines, whole
from .scene import Scene, section
from .setup import Setup


def last_step(setup: Setup, scene: Scene, allowance: int) -> str:
    """Return what the model wrote last and what followed, with the documents cut down to ``allowance`` tokens."""
    entries = scene.view.entries
    since = list(takewhile(lambda entry: not is_policy_call(entry), reversed(entries)))

    if len(since) == len(entries):
        return ""

    last = entries[len(entries) - len(since) - 1 :]
    fetched = [cast(str, entry.op.body["raw_blob"]) for entry in last if entry.op.type is OpType.SOURCE_FETCHED]

    def account(shown: Callable[[str], str]) -> str:
        lines = [line for entry in last for line in step_lines(entry, scene.view, scene.names, shown)]

        return section("Last step", lines)

    if setup.counter.count(account(whole)) <= allowance:
        return account(whole)

    sizes = [setup.counter.count(document_text(scene.view, raw_blob)) for raw_blob in fetched]
    allotted = iter(shares(sizes, allowance - setup.counter.count(account(lambda _: ""))))
    terms = _search_terms(scene, last)

    return account(lambda text: excerpt(text, terms, next(allotted), setup.counter))


def _search_terms(scene: Scene, last: Sequence[Entry]) -> list[str]:
    """Return the words to look for in the documents of a step: those it searched for, or else those of the open questions."""
    searched = [cast(str, entry.op.body["text"]) for entry in last if entry.op.type is OpType.QUERY_ISSUED]
    asked = [scene.state.questions[question].text for question in scene.open_questions()]

    return [word for text in searched or asked for word in text.split()]
