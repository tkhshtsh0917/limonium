"""Fitting the account of some entries into an allowance: its documents are cut down, and nothing else is."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import cast

from ..contract import Entry, OpType
from ..ports import TaskView, TokenCounter
from .excerpt import excerpt, shares
from .history import PastOutput, document_text, step_lines, whole
from .terms import words_of


def fitted(
    entries: Sequence[Entry],
    view: TaskView,
    names: dict[str, str],
    terms: Sequence[str],
    allowance: int,
    counter: TokenCounter,
    laid_out: Callable[[list[str]], str],
    past: PastOutput = PastOutput.OUTSIDE_THINKING,
) -> str:
    """Return the account of ``entries`` as ``laid_out`` writes it, with its documents cut down to ``allowance`` tokens.

    An account that fits is returned whole. Otherwise the documents share what the other lines leave
    of the allowance, and each shows the passages around ``terms``. ``past`` says how what the model
    wrote is shown.
    """

    def account(shown: Callable[[str], str]) -> str:
        return laid_out([line for entry in entries for line in step_lines(entry, view, names, shown, past)])

    if counter.count(account(whole)) <= allowance:
        return account(whole)

    fetched = [cast(str, entry.op.body["raw_blob"]) for entry in entries if entry.op.type is OpType.SOURCE_FETCHED]
    sizes = [counter.count(document_text(view, raw_blob)) for raw_blob in fetched]
    allotted = iter(shares(sizes, allowance - counter.count(account(lambda _: ""))))

    return account(lambda text: excerpt(text, terms, next(allotted), counter))


def searched_words(entries: Sequence[Entry]) -> list[str]:
    """Return the words of the searches that ``entries`` issued."""
    searched = [cast(str, entry.op.body["text"]) for entry in entries if entry.op.type is OpType.QUERY_ISSUED]

    return words_of(searched)
