"""An episode over the corpus of the ledger tests, and ways to look into its contexts."""

from __future__ import annotations

from typing import Any

from helpers import fields
from ledger_corpus import QUESTION, TASK, Corpus, Shelf

from limonium import (
    Completion,
    Episode,
    Harness,
    ManualClock,
    MemoryBlobStore,
    MemoryLog,
    Ports,
    Renderer,
    TaskSpec,
    TaskView,
)
from limonium.contract import Criteria, OpType, fold
from limonium.render import Ledger


def open_episode(renderer: Renderer | None = None, *, budget: int = 8_000, min_sources: int = 1) -> Episode:
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock())
    spec = TaskSpec(TASK, QUESTION, Criteria(0, min_sources))
    harness = Harness(search=Corpus(), renderer=renderer or Ledger(), fetch=Shelf(), context_tokens=budget)

    return Episode.open(spec, ports, harness)


def take(episode: Episode, *outputs: str) -> str:
    """Let the model write ``outputs`` one step after another, and return the context that follows."""
    for output in outputs:
        episode.context()
        episode.step(Completion(text=output, model="model@1"))

    return episode.context()


def section(context: str, title: str) -> str:
    return context.split(f"\n{title}:\n")[1].split("\n\n")[0]


def memos(episode: Episode) -> list[Any]:
    rendered = [entry.op for entry in episode.kernel.entries() if entry.op.type is OpType.VIEW_RENDERED]

    return [fields(op).get("memo") for op in rendered]


def view_of(episode: Episode) -> TaskView:
    """The task as a renderer would see it if it were asked again now."""
    return TaskView(episode.kernel.state, episode.kernel.entries(), episode.kernel.blobs)


def last_view(episode: Episode) -> TaskView:
    """The task as the renderer saw it for the last context."""
    before = episode.kernel.entries()[:-1]

    return TaskView(fold(before), before, episode.kernel.blobs)
