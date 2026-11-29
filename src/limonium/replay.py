"""Replay: carrying a recorded task out again, without a model and without the tools.

What the model wrote and what the tools returned are in the log and the blobs. Replaying them through
a fresh episode must arrive at the same state and render the same contexts: that is what makes a
log a record of the task, and not only of its outcome.
"""

from __future__ import annotations

import json
from collections import defaultdict, deque
from collections.abc import Sequence
from typing import cast

from .clocks import ManualClock
from .contract import Entry, OpType, QuoteLimits, criteria_from, fold, state_hash
from .episode import HARNESS, NO_SUCH_TOOL, Completion, Episode, EpisodeError, Harness
from .extract import PlainText
from .kernel import Ports, TaskSpec
from .memory import MemoryLog
from .ports import BlobStore, Exhaustion, Extractor, Fetched, Renderer, SourceNotFound


class ReplayError(ValueError):
    """A replay did not go the way the log says the task went."""


class _RecordedSearch:
    """A search tool that returns what the log says each search returned, in the order they were made."""

    def __init__(self, name: str, results: dict[str, deque[list[Fetched]]]) -> None:
        self.name = name
        self._results = results

    def search(self, query: str) -> Sequence[Fetched]:
        if not self._results[query]:
            raise ReplayError(f"the log holds no further search for {query!r}")

        return self._results[query].popleft()


class _RecordedFetch:
    """A fetch tool that returns what the log says each URL served, and nothing for a URL it does not name."""

    name = "replay@0"

    def __init__(self, documents: dict[str, deque[Fetched]]) -> None:
        self._documents = documents

    def fetch(self, url: str) -> Fetched:
        if not self._documents[url]:
            raise SourceNotFound(url)

        return self._documents[url].popleft()


def replay(
    entries: Sequence[Entry],
    blobs: BlobStore,
    renderer: Renderer,
    exhaustion: Exhaustion,
    extractor: Extractor | None = None,
) -> Episode:
    """Carry the task of the log ``entries`` out again from what was recorded, and return the episode.

    The log must be one that an episode wrote. The renderer, the detector and the extractor must be
    those the task was opened with.

    Raises:
        ReplayError: if the replay renders another context than the log did, or arrives at another state.
        BlobNotFound: if an output or a document that the log names is not in ``blobs``.
    """
    ports = Ports(log=MemoryLog(), blobs=blobs, clock=ManualClock(), extractor=extractor or PlainText())
    episode = Episode.open(_spec(entries, blobs), ports, _harness(entries, blobs, renderer, exhaustion))
    calls = [
        entry.op for entry in entries if entry.op.type is OpType.MODEL_CALLED and entry.op.body["role"] == "policy"
    ]
    views = [entry.op for entry in entries if entry.op.type is OpType.VIEW_RENDERED]

    try:
        for call in calls:
            episode.context()
            episode.step(_completion(call.body, blobs))

        if len(views) > len(calls):
            episode.context()
    except EpisodeError as error:
        raise ReplayError("the replay ended before the log did") from error

    again = [entry.op for entry in episode.kernel.entries() if entry.op.type is OpType.VIEW_RENDERED]

    for recorded, rendered in zip(views, again, strict=True):
        if recorded.body["view_hash"] != rendered.body["view_hash"]:
            raise ReplayError(f"the context of step {recorded.step} differs from the one in the log")

    if state_hash(episode.kernel.state) != state_hash(fold(entries)):
        raise ReplayError("the replay arrives at another state than the log")

    return episode


def _spec(entries: Sequence[Entry], blobs: BlobStore) -> TaskSpec:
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


def _harness(entries: Sequence[Entry], blobs: BlobStore, renderer: Renderer, exhaustion: Exhaustion) -> Harness:
    """Return a harness with the limits of the recorded one, whose tools return what the log holds."""
    limits = json.loads(blobs.get(cast(str, entries[0].op.body["config_hash"])))["settings"][HARNESS]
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

    return Harness(
        search=_RecordedSearch(search_tool, searches),
        renderer=renderer,
        fetch=_RecordedFetch(opened) if had_fetch else None,
        max_steps=limits["max_steps"],
        context_tokens=limits["context_tokens"],
        max_vetoes=limits["max_vetoes"],
        exhaustion=exhaustion,
    )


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


def _completion(body: object, blobs: BlobStore) -> Completion:
    call = cast("dict[str, object]", body)

    return Completion(
        text=blobs.get(cast(str, call["output_blob"])).decode("utf-8"),
        model=cast(str, call["model"]),
        tokens_in=cast(int, call["tokens_in"]),
        tokens_cached=cast(int, call["tokens_cached"]),
        tokens_out=cast(int, call["tokens_out"]),
        wall_ms=cast(int, call["wall_ms"]),
    )
