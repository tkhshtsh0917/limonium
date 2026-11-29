"""Reading out of a log what its task was opened with, what its tools returned and what the model wrote."""

from __future__ import annotations

import json
from collections import defaultdict, deque
from collections.abc import Sequence
from typing import cast

from ..contract import Entry, OpType, QuoteLimits, criteria_from
from ..episode import HARNESS, NO_SUCH_TOOL, Completion, Harness
from ..kernel import TaskSpec
from ..ports import BlobStore, Exhaustion, Fetched, Renderer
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


def recorded_harness(entries: Sequence[Entry], blobs: BlobStore, renderer: Renderer, exhaustion: Exhaustion) -> Harness:
    """Return a harness with the limits of the recorded one, whose tools return what the log holds."""
    limits = json.loads(blobs.get(cast(str, entries[0].op.body["config_hash"])))["settings"][HARNESS]
    search, fetch = _recorded_tools(entries, blobs)

    return Harness(
        search=search,
        renderer=renderer,
        fetch=fetch,
        max_steps=limits["max_steps"],
        context_tokens=limits["context_tokens"],
        max_vetoes=limits["max_vetoes"],
        exhaustion=exhaustion,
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


def recorded_completion(body: object, blobs: BlobStore) -> Completion:
    """Return what the model returned in a recorded call, read from the body of the call."""
    call = cast("dict[str, object]", body)

    return Completion(
        text=blobs.get(cast(str, call["output_blob"])).decode("utf-8"),
        model=cast(str, call["model"]),
        tokens_in=cast(int, call["tokens_in"]),
        tokens_cached=cast(int, call["tokens_cached"]),
        tokens_out=cast(int, call["tokens_out"]),
        wall_ms=cast(int, call["wall_ms"]),
    )
