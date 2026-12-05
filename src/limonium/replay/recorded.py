"""Reading out of a log what its task was opened with, what its tools returned and what the model wrote."""

from __future__ import annotations

import json
from collections import defaultdict, deque
from collections.abc import Sequence
from typing import cast

from ..contract import Entry, OpType, QuoteLimits, criteria_from
from ..episode import (
    ADVISERS,
    HARNESS,
    NO_SUCH_TOOL,
    QUOTE_REPEATS,
    REPEATS,
    STATE_WRITER,
    Harness,
    QuoteRepeats,
    Repeats,
)
from ..kernel import TaskSpec
from ..ports import BlobStore, Exhaustion, Fetched, Renderer
from .advisers import recorded_advisers
from .notes import recorded_writer
from .tools import RecordedFetch, RecordedSearch


def recorded_spec(entries: Sequence[Entry], blobs: BlobStore) -> TaskSpec:
    """Return what the task of ``entries`` was opened with."""
    opened = entries[0].op
    config = json.loads(blobs.get(cast(str, opened.body["config_hash"])))
    parts = [
        cast(str, entry.op.body["text"])
        for entry in entries
        if entry.op.type is OpType.QUESTION_OPENED and entry.op.step == 0 and "parent" in entry.op.body
    ]

    return TaskSpec(
        task=opened.task,
        question_text=cast(str, opened.body["question_text"]),
        criteria=criteria_from(opened.body["criteria"]),
        seed=cast(int, opened.body["seed"]),
        quote_limits=QuoteLimits(**config["quote_limits"]),
        settings={name: value for name, value in config["settings"].items() if name != HARNESS},
        parts=parts,
    )


def recorded_harness(
    entries: Sequence[Entry],
    blobs: BlobStore,
    renderer: Renderer,
    exhaustion: Exhaustion,
    part: Sequence[Entry] | None = None,
) -> Harness:
    """Return a harness with the limits of the recorded one, whose tools and helpers say what the log holds.

    They say what ``part`` of the log holds, or the whole log: a task that went on after its process
    stopped is replayed one run at a time.
    """
    limits = json.loads(blobs.get(cast(str, entries[0].op.body["config_hash"])))["settings"][HARNESS]
    part = entries if part is None else part
    search, fetch = _recorded_tools(part, blobs)

    return Harness(
        search=search,
        renderer=renderer,
        fetch=fetch,
        max_steps=limits["max_steps"],
        context_tokens=limits["context_tokens"],
        max_vetoes=limits["max_vetoes"],
        exhaustion=exhaustion,
        advisers=recorded_advisers(part, blobs, limits.get(ADVISERS, {})),
        state_writer=recorded_writer(part, blobs, limits.get(STATE_WRITER)),
        repeats=Repeats(limits.get(REPEATS, Repeats.CARRIED_OUT.value)),
        quote_repeats=QuoteRepeats(limits.get(QUOTE_REPEATS, QuoteRepeats.SAME_REASON.value)),
    )


def _recorded_tools(entries: Sequence[Entry], blobs: BlobStore) -> tuple[RecordedSearch, RecordedFetch | None]:
    """Return tools that hand out, in the order of the log, what its searches returned and what it opened."""
    searches: dict[str, deque[list[Fetched]]] = defaultdict(deque)
    opened: dict[str, deque[Fetched]] = defaultdict(deque)
    search_tool = "replay@0"
    returning: list[Fetched] | None = None
    had_fetch = True

    for entry in entries:
        op, body = entry.op, entry.op.body

        if op.type is OpType.QUERY_ISSUED:
            returning = []
            searches[cast(str, body["text"])].append(returning)
            search_tool = cast(str, body["tool"])
        elif op.type is OpType.QUERY_RETURNED:
            returning = None
        elif op.type is OpType.SOURCE_FETCHED and returning is not None:
            returning.append(_fetched(entry, blobs))
        elif op.type is OpType.SOURCE_FETCHED:
            opened[cast(str, body["url"])].append(_fetched(entry, blobs))
        elif op.type is OpType.PROPOSAL_REJECTED and body["reason_code"] == NO_SUCH_TOOL:
            had_fetch = False

    return RecordedSearch(search_tool, searches), RecordedFetch(opened) if had_fetch else None


def _fetched(entry: Entry, blobs: BlobStore) -> Fetched:
    body = entry.op.body

    return Fetched(
        tool=entry.op.actor.removeprefix("tool:"),
        url=cast(str, body["url"]),
        site=cast(str, body["site"]),
        content=blobs.get(cast(str, body["raw_blob"])),
        http_status=cast(int, body["http_status"]),
        wall_ms=cast(int, body["wall_ms"]),
        fetched_at=cast(int, body["fetched_at"]),
    )
