"""Advisers that say again what the log records they said, in the order they said it."""

from __future__ import annotations

import json
from collections import deque
from collections.abc import Mapping, Sequence
from typing import Any, cast

from ..calls import ADVICE, JUDGE, SEARCH_ADVICE, STOP_ADVICE
from ..contract import Entry, OpType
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
        body = entry.op.body

        settings = cast(str, body.get("params_hash", ""))

        if entry.op.type is OpType.MODEL_CALLED and body["role"] == JUDGE and settings in blobs:
            params = json.loads(blobs.get(settings))

            if params.get(ADVICE) in given:
                given[params[ADVICE]].append(_advice(body, blobs))

    advisers = {kind: RecordedAdviser(name, given[kind]) for kind, name in named.items()}

    return Advisers(stop=advisers.get(STOP_ADVICE), search=advisers.get(SEARCH_ADVICE))


def _advice(body: Mapping[str, Any], blobs: BlobStore) -> Advice:
    # The recorded settings name the kind of advice and the adviser already; recording them again changes nothing.
    return Advice(blobs.get(body["input_blob"]).decode("utf-8"), recorded_completion(body, blobs))
