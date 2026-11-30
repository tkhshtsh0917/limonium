"""The bill of a task as its contexts imply it: what two contexts share from the start is read from a cache."""

from __future__ import annotations

from collections.abc import Sequence
from os.path import commonprefix
from typing import cast

from ..calls import POLICY, is_policy_call
from ..contract import Entry, OpType
from ..ports import BlobStore, TokenCounter
from .counts import bill
from .estimate import ByteEstimate
from .prices import DEFAULT_PRICES, CallCost, Prices, Usage


def usage(
    entries: Sequence[Entry],
    blobs: BlobStore,
    prices: Prices = DEFAULT_PRICES,
    counter: TokenCounter | None = None,
) -> Usage:
    """Return what the log ``entries`` shows was spent, reading contexts and outputs from ``blobs``.

    The tokens of a call are counted here, not taken from what was reported: the part of a context
    that it shares from the start with the context before it counts as read from a cache. Calls of
    models other than the policy, such as advisers, are billed apart, each against the call before
    it of the same role, purpose and model.

    Raises:
        BlobNotFound: if a context or an output that the log names is not in the store.
    """
    counter = counter or ByteEstimate()
    calls: dict[bool, list[CallCost]] = {True: [], False: []}
    # The policy's contexts follow each other. Any other model reads from a cache of its own: its input
    # is compared with the one before it of the same role, purpose and model.
    previous: dict[tuple[object, ...], str] = {}

    for entry in entries:
        if entry.op.type is OpType.MODEL_CALLED:
            policy = is_policy_call(entry)
            caller = (POLICY,) if policy else _helper(entry)
            context, output = _text(blobs, entry, "input_blob"), _text(blobs, entry, "output_blob")
            cost = _call_cost(entry.op.step, previous.get(caller, ""), context, output, prices, counter)
            calls[policy].append(cost)
            previous[caller] = context

    return bill(entries, calls[True], calls[False])


def _helper(entry: Entry) -> tuple[object, ...]:
    """Return what tells the calls of one helper from those of another: role, purpose and model."""
    body = entry.op.body

    return body["role"], body.get("purpose"), body["model"]


def _call_cost(step: int, previous: str, context: str, output: str, prices: Prices, counter: TokenCounter) -> CallCost:
    cached = counter.count(commonprefix([previous, context]))
    uncached = max(counter.count(context) - cached, 0)

    return prices.cost_of_call(step, cached, uncached, counter.count(output))


def _text(blobs: BlobStore, entry: Entry, field: str) -> str:
    return blobs.get(cast(str, entry.op.body[field])).decode("utf-8")
