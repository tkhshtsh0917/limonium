"""The bill of a task as its contexts imply it: what two contexts share from the start is read from a cache."""

from __future__ import annotations

from collections.abc import Sequence
from os.path import commonprefix
from typing import cast

from ..calls import is_policy_call
from ..contract import Entry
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
    that it shares from the start with the context before it counts as read from a cache.

    Raises:
        BlobNotFound: if a context or an output that the log names is not in the store.
    """
    counter = counter or ByteEstimate()
    calls: list[CallCost] = []
    previous = ""

    for entry in entries:
        if is_policy_call(entry):
            context = _text(blobs, entry, "input_blob")
            calls.append(
                _call_cost(entry.op.step, previous, context, _text(blobs, entry, "output_blob"), prices, counter)
            )
            previous = context

    return bill(entries, calls)


def _call_cost(step: int, previous: str, context: str, output: str, prices: Prices, counter: TokenCounter) -> CallCost:
    cached = counter.count(commonprefix([previous, context]))
    uncached = max(counter.count(context) - cached, 0)

    return prices.cost_of_call(step, cached, uncached, counter.count(output))


def _text(blobs: BlobStore, entry: Entry, field: str) -> str:
    return blobs.get(cast(str, entry.op.body[field])).decode("utf-8")
