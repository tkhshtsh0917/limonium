"""Accounting: what a task cost, computed from its log.

Costs are never stored. Every op that spends something records what it spent, so the bill can be
written out for any prefix of a log, and two ways of running a task can be compared at an equal
budget.

The cost of a model call follows what providers charge for. A context is compared with the context
of the call before it: the part they share from the start is read from the cache, the rest is new
input. A context that grows by appending is cheap; one that changes near its start is paid for in
full. Tokens are counted with the task's own counter, so the bill does not depend on what a provider
reports.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from os.path import commonprefix
from typing import cast

from .contract import Entry, OpType
from .ports import BlobStore, TokenCounter


class ByteEstimate:
    """Counts a token for every four bytes of UTF-8, rounded up. Rough, cheap and the same everywhere."""

    name = "bytes4@1"

    def count(self, text: str) -> int:
        """Return the estimated number of tokens in ``text``."""
        return -(-len(text.encode("utf-8", errors="replace")) // 4)


@dataclass(frozen=True, slots=True)
class Prices:
    """What a token costs, in units of reading one token from the cache."""

    uncached: int = 10
    output: int = 40


@dataclass(frozen=True, slots=True)
class CallCost:
    """The cost of one call of the policy model."""

    step: int
    cached_tokens: int
    uncached_tokens: int
    output_tokens: int
    cost: int


@dataclass(frozen=True, slots=True)
class Usage:
    """What a log shows was spent.

    `calls` holds the calls of the policy model in order. `wall_ms` adds up the durations that ops
    measured. The `reported` counts are what the model's provider said, kept for reference only.
    """

    calls: tuple[CallCost, ...]
    searches: int
    fetches: int
    rejections: int
    wall_ms: int
    reported_tokens_in: int
    reported_tokens_out: int

    @property
    def cost(self) -> int:
        """The cost of all calls together."""
        return sum(call.cost for call in self.calls)


DEFAULT_PRICES = Prices()
_POLICY = "policy"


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
        if entry.op.type is OpType.MODEL_CALLED and entry.op.body["role"] == _POLICY:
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
