"""Model calls in a log: the calls of the policy model, the purposes helpers are called for, and the advice given."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import cast

from .contract import Entry, OpType
from .ports import BlobStore

# The role of the model that carries a task forward.
POLICY = "policy"
# The role of a model that decides nothing in the state: an adviser, a writer of notes, a scorer.
HELPER = "helper"

# The purposes this package calls helpers for. A caller names purposes of its own the same way.
STOP_ADVICE = "advice.stop"
SEARCH_ADVICE = "advice.search"
STATE_NOTES = "notes.state"
_ADVICE = "advice."

# What the recorded settings of a helper's call add: the name of the adviser or of the writer that was called.
ADVISER = "adviser"
WRITER = "writer"


def is_policy_call(entry: Entry) -> bool:
    """Tell whether ``entry`` records a call of the policy model."""
    return entry.op.type is OpType.MODEL_CALLED and entry.op.body["role"] == POLICY


def purpose_of(entry: Entry) -> str | None:
    """Return the purpose that the model call ``entry`` states, or None if it states none or is no model call."""
    if entry.op.type is not OpType.MODEL_CALLED:
        return None

    return cast("str | None", entry.op.body.get("purpose"))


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
    """Return, in order, the advice that the log ``entries`` records: the calls whose purpose begins with ``advice.``.

    The adviser's name is read from the settings of its call, and is empty when ``blobs`` does not hold them.

    Raises:
        BlobNotFound: if what an adviser was asked, or what it said, is not in the store.
    """
    given = []

    for entry in entries:
        kind = purpose_of(entry)

        if kind is None or not kind.startswith(_ADVICE):
            continue

        body = entry.op.body
        settings = cast(str, body["params_hash"])
        adviser = json.loads(blobs.get(settings)).get(ADVISER, "") if settings in blobs else ""
        prompt, text = (blobs.get(cast(str, body[field])).decode("utf-8") for field in ("input_blob", "output_blob"))

        given.append(AdviceGiven(entry.op.step, kind, adviser, cast(str, body["model"]), prompt, text))

    return given
