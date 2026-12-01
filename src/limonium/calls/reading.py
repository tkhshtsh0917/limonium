"""Reading the calls of helpers back from a log: every one of them, or the advice among them."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import cast

from ..contract import Entry
from ..ports import BlobStore
from .names import ADVICE, NAMED_BY, is_helper_call


@dataclass(frozen=True, slots=True)
class HelperCall:
    """A call of a helper in step `step`: what it was for, who was called, with which model, and what passed."""

    step: int
    purpose: str
    name: str
    model: str
    prompt: str
    text: str


@dataclass(frozen=True, slots=True)
class AdviceGiven:
    """What an adviser said in step `step`: the kind of advice, who gave it, with which model, about what."""

    step: int
    kind: str
    adviser: str
    model: str
    prompt: str
    text: str


def helper_calls(entries: Sequence[Entry], blobs: BlobStore) -> list[HelperCall]:
    """Return, in order, the calls of helpers that the log ``entries`` records, whoever recorded them.

    The name of who was called is read from the settings of the call, and is empty when ``blobs`` does not hold them.

    Raises:
        BlobNotFound: if what a helper was given, or what it returned, is not in the store.
    """
    return [_helper_call(entry, blobs) for entry in entries if is_helper_call(entry)]


def advice_given(entries: Sequence[Entry], blobs: BlobStore) -> list[AdviceGiven]:
    """Return, in order, the advice that the log ``entries`` records: the calls whose purpose begins with ``advice.``.

    The adviser's name is read from the settings of its call, and is empty when ``blobs`` does not hold them.

    Raises:
        BlobNotFound: if what an adviser was asked, or what it said, is not in the store.
    """
    return [
        AdviceGiven(call.step, call.purpose, call.name, call.model, call.prompt, call.text)
        for call in helper_calls(entries, blobs)
        if call.purpose.startswith(ADVICE)
    ]


def _helper_call(entry: Entry, blobs: BlobStore) -> HelperCall:
    body = entry.op.body
    settings = cast(str, body["params_hash"])
    recorded = json.loads(blobs.get(settings)) if settings in blobs else {}
    name = next((recorded[key] for key in NAMED_BY if key in recorded), "")
    prompt, text = (blobs.get(cast(str, body[field])).decode("utf-8") for field in ("input_blob", "output_blob"))

    return HelperCall(entry.op.step, cast(str, body["purpose"]), name, cast(str, body["model"]), prompt, text)
