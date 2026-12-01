"""The calls that the driver of a recorded episode made beside the policy, and where in the task each one stands."""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from typing import cast

from ..calls import CALLED, RESERVED, is_helper_call, is_policy_call, purpose_of
from ..contract import Entry, OpType
from ..episode import Episode
from ..ports import Advice, BlobStore
from .completions import recorded_completion


@dataclass(frozen=True, slots=True)
class _Outside:
    purpose: str
    name: str
    said: Advice


class OutsideCalls:
    """The calls a driver recorded, by the place they stand in: before a context is shown, or while it is shown.

    A place is counted by the contexts the log has rendered up to it.
    """

    def __init__(self, entries: Sequence[Entry], blobs: BlobStore) -> None:
        self._before: dict[int, list[_Outside]] = defaultdict(list)
        self._shown: dict[int, list[_Outside]] = defaultdict(list)
        contexts, shown = 0, False

        for entry in entries:
            if entry.op.type is OpType.VIEW_RENDERED:
                contexts, shown = contexts + 1, True
            elif is_policy_call(entry):
                shown = False
            elif is_helper_call(entry) and purpose_of(entry) not in RESERVED:
                (self._shown if shown else self._before)[contexts].append(_outside(entry, blobs))

    def record_before(self, episode: Episode, contexts: int) -> None:
        """Record in ``episode`` the calls made after ``contexts`` contexts, while none was shown."""
        _record(episode, self._before[contexts])

    def record_shown(self, episode: Episode, contexts: int) -> None:
        """Record in ``episode`` the calls made while the context that is number ``contexts`` was shown."""
        _record(episode, self._shown[contexts])


def _outside(entry: Entry, blobs: BlobStore) -> _Outside:
    body = entry.op.body
    settings = cast(str, body["params_hash"])
    name = json.loads(blobs.get(settings)).get(CALLED, "") if settings in blobs else ""
    prompt = blobs.get(cast(str, body["input_blob"])).decode("utf-8")

    return _Outside(cast(str, body["purpose"]), name, Advice(prompt, recorded_completion(body, blobs)))


def _record(episode: Episode, calls: Sequence[_Outside]) -> None:
    for call in calls:
        episode.record_helper(call.purpose, call.said, call.name)
