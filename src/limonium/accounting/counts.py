"""Putting a bill together: the calls of the models, and what else a log counts."""

from __future__ import annotations

from collections.abc import Sequence
from typing import cast

from ..contract import Entry, OpType
from .prices import CallCost, Usage


def bill(entries: Sequence[Entry], calls: Sequence[CallCost], helpers: Sequence[CallCost] = ()) -> Usage:
    """Return the bill of the log ``entries``, given what its calls of the policy model and of other models cost."""
    return Usage(
        calls=tuple(calls),
        searches=_count(entries, OpType.QUERY_ISSUED),
        fetches=_count(entries, OpType.SOURCE_FETCHED),
        rejections=_count(entries, OpType.PROPOSAL_REJECTED),
        wall_ms=_total(entries, "wall_ms"),
        reported_tokens_in=_total(entries, "tokens_in"),
        reported_tokens_out=_total(entries, "tokens_out"),
        helpers=tuple(helpers),
    )


def _count(entries: Sequence[Entry], op_type: OpType) -> int:
    return sum(entry.op.type is op_type for entry in entries)


def _total(entries: Sequence[Entry], field: str) -> int:
    return sum(cast(int, entry.op.body[field]) for entry in entries if field in entry.op.body)
