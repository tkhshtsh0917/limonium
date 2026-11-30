"""Model calls in a log: the calls of the policy model, and the advice that advisers gave."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import cast

from .contract import Entry, OpType
from .ports import BlobStore

# The role of the model that carries a task forward. Judges and other helpers are called under other roles.
POLICY = "policy"
# The role of judges, and of advisers.
JUDGE = "judge"
# What the recorded settings of an adviser's call add: which kind of advice it was, and who gave it.
ADVICE = "advice"
ADVISER = "adviser"
STOP_ADVICE = "stop"
SEARCH_ADVICE = "search"
# The role of a writer of notes, and what the recorded settings of its call add: what it wrote, and who wrote it.
EXTRACTOR = "extractor"
WRITTEN = "written"
WRITER = "writer"
STATE_NOTES = "state"


def is_policy_call(entry: Entry) -> bool:
    """Tell whether ``entry`` records a call of the policy model."""
    return entry.op.type is OpType.MODEL_CALLED and entry.op.body["role"] == POLICY


@dataclass(frozen=True, slots=True)
class AdviceGiven:
    """What an adviser said in step `step`: the kind of advice, who gave it, with which model, about what."""

    step: int
    kind: str
    adviser: str
    model: str
    prompt: str
    text: str


def advice_given(entries: Sequence[Entry], blobs: BlobStore) -> list[AdviceGiven]:
    """Return, in order, the advice that the log ``entries`` records.

    Calls of judges whose settings are not in ``blobs``, or name no kind of advice, are left out.
    """
    given = []

    for entry in entries:
        body = entry.op.body

        if entry.op.type is not OpType.MODEL_CALLED or body["role"] != JUDGE:
            continue

        settings = cast(str, body["params_hash"])
        params = json.loads(blobs.get(settings)) if settings in blobs else {}

        if ADVICE in params:
            prompt, text = (
                blobs.get(cast(str, body[field])).decode("utf-8") for field in ("input_blob", "output_blob")
            )
            given.append(
                AdviceGiven(entry.op.step, params[ADVICE], params[ADVISER], cast(str, body["model"]), prompt, text)
            )

    return given
