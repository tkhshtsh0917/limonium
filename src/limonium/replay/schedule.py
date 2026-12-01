"""What whoever drove a recorded episode did, in the order of the log: shown contexts, steps, calls of its own, resumptions."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import cast

from ..calls import CALLED, RESERVED, is_helper_call, is_policy_call, purpose_of
from ..contract import Entry, OpType
from ..episode import Episode
from ..ports import Advice, BlobStore
from .completions import recorded_completion


def driven(entries: Sequence[Entry]) -> list[Entry]:
    """Return, in order, the entries that whoever drove the episode caused, each by one call of the episode."""
    return [entry for entry in entries if _driven(entry)]


def resumptions(entries: Sequence[Entry]) -> list[int]:
    """Return, in order, the positions of the entries that record that the task went on after its process stopped."""
    return [entry.seq for entry in entries if entry.op.type is OpType.RUN_RESUMED]


def carry_out(episode: Episode, entry: Entry, blobs: BlobStore) -> None:
    """Do again in ``episode`` what caused ``entry``: show a context, take a step, or record a call of a helper."""
    if entry.op.type is OpType.VIEW_RENDERED:
        episode.context()
    elif is_policy_call(entry):
        episode.step(recorded_completion(entry.op.body, blobs))
    else:
        _record_outside(episode, entry, blobs)


def _driven(entry: Entry) -> bool:
    if entry.op.type in (OpType.VIEW_RENDERED, OpType.RUN_RESUMED) or is_policy_call(entry):
        return True

    return is_helper_call(entry) and purpose_of(entry) not in RESERVED


def _record_outside(episode: Episode, entry: Entry, blobs: BlobStore) -> None:
    body = entry.op.body
    settings = cast(str, body["params_hash"])
    name = json.loads(blobs.get(settings)).get(CALLED, "") if settings in blobs else ""
    prompt = blobs.get(cast(str, body["input_blob"])).decode("utf-8")
    said = Advice(prompt, recorded_completion(body, blobs))

    episode.record_helper(cast(str, body["purpose"]), said, name)
