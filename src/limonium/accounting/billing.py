"""Computing the bill of a task from its log."""

from __future__ import annotations

from collections.abc import Sequence
from os.path import commonprefix
from typing import cast

from ..calls import is_policy_call
from ..contract import Entry, OpType
from ..ports import BlobStore, TokenCounter
from .estimate import ByteEstimate
from .prices import DEFAULT_PRICES, CallCost, Prices, Usage


def usage(
    entries: Sequence[Entry],
    blobs: BlobStore,
    prices: Prices = DEFAULT_PRICES,
    counter: TokenCounter | None = None,
) -> Usage:
    """Return what the log ``entries`` shows was spent, reading contexts and outputs from ``blobs``.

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

    return Usage(
        calls=tuple(calls),
        searches=_count(entries, OpType.QUERY_ISSUED),
        fetches=_count(entries, OpType.SOURCE_FETCHED),
        rejections=_count(entries, OpType.PROPOSAL_REJECTED),
        wall_ms=_total(entries, "wall_ms"),
        reported_tokens_in=_total(entries, "tokens_in"),
        reported_tokens_out=_total(entries, "tokens_out"),
    )


def _call_cost(step: int, previous: str, context: str, output: str, prices: Prices, counter: TokenCounter) -> CallCost:
    cached = counter.count(commonprefix([previous, context]))
    uncached = max(counter.count(context) - cached, 0)
    produced = counter.count(output)

    return CallCost(
        step=step,
        cached_tokens=cached,
        uncached_tokens=uncached,
        output_tokens=produced,
        cost=cached + uncached * prices.uncached + produced * prices.output,
    )


def _text(blobs: BlobStore, entry: Entry, field: str) -> str:
    return blobs.get(cast(str, entry.op.body[field])).decode("utf-8")


def _count(entries: Sequence[Entry], op_type: OpType) -> int:
    return sum(entry.op.type is op_type for entry in entries)


def _total(entries: Sequence[Entry], field: str) -> int:
    return sum(cast(int, entry.op.body[field]) for entry in entries if field in entry.op.body)
