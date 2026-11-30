"""The bill of a task as the side that ran the model reported it."""

from __future__ import annotations

from collections.abc import Sequence
from typing import cast

from ..calls import is_policy_call
from ..contract import Entry, OpType
from .counts import bill
from .prices import DEFAULT_PRICES, CallCost, Prices, Usage


def reported_usage(entries: Sequence[Entry], prices: Prices = DEFAULT_PRICES) -> Usage:
    """Return what the log ``entries`` shows was spent, with the tokens of each call as they were reported.

    `usage` counts the tokens itself and takes what two contexts share from the start as read from a
    cache. Not every way of running a model reads that much from its cache. This bill takes the
    numbers that the log records for each call instead: `tokens_in` is the whole input, and
    `tokens_cached` is the part of it that was read from a cache.

    Raises:
        ValueError: if a call reports more tokens read from the cache than tokens of input.
    """
    calls = [entry for entry in entries if entry.op.type is OpType.MODEL_CALLED]
    policy = [_reported_cost(entry, prices) for entry in calls if is_policy_call(entry)]

    return bill(entries, policy, [_reported_cost(entry, prices) for entry in calls if not is_policy_call(entry)])


def _reported_cost(entry: Entry, prices: Prices) -> CallCost:
    body = entry.op.body
    taken, cached = cast(int, body["tokens_in"]), cast(int, body["tokens_cached"])

    if cached > taken:
        raise ValueError(f"step {entry.op.step} reports {cached} tokens read from the cache out of {taken} of input")

    return prices.cost_of_call(entry.op.step, cached, taken - cached, cast(int, body["tokens_out"]))
