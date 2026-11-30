"""Advisers that say again what the log records they said, in the order they said it."""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping, Sequence
from typing import Any

from ..calls import SEARCH_ADVICE, STOP_ADVICE, purpose_of
from ..contract import Entry
from ..episode import Advisers
from ..ports import Advice, BlobStore, TaskView
from .completions import recorded_completion
from .tools import ReplayError


class RecordedAdviser:
    """Gives the advice the log records for one kind of advice, one piece after another."""

    def __init__(self, name: str, advice: deque[Advice]) -> None:
        self.name = name
        self._advice = advice

    def advise(self, view: TaskView, *about: Any) -> Advice:
        """Return the next piece of advice the log records, whatever it is asked about."""
        if not self._advice:
            raise ReplayError(f"the log holds no further advice from {self.name}")

        return self._advice.popleft()


def recorded_advisers(entries: Sequence[Entry], blobs: BlobStore, named: Mapping[str, str]) -> Advisers:
    """Return advisers for the kinds of advice in ``named``, each by the name it had, saying what the log records."""
    given: dict[str, deque[Advice]] = {kind: deque() for kind in named}

    for entry in entries:
        kind = purpose_of(entry)

        if kind in given:
            given[kind].append(_advice(entry.op.body, blobs))

    advisers = {kind: RecordedAdviser(name, given[kind]) for kind, name in named.items()}

    return Advisers(stop=advisers.get(STOP_ADVICE), search=advisers.get(SEARCH_ADVICE))


def _advice(body: Mapping[str, Any], blobs: BlobStore) -> Advice:
    # The recorded settings name the adviser already; recording the name again changes nothing.
    return Advice(blobs.get(body["input_blob"]).decode("utf-8"), recorded_completion(body, blobs))
