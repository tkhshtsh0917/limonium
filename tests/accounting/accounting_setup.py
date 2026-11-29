"""A renderer that shows given contexts, and a task run with it: shared by the tests of accounting."""

from __future__ import annotations

from collections.abc import Sequence

from limonium import (
    Completion,
    Episode,
    Fetched,
    Harness,
    ManualClock,
    MemoryBlobStore,
    MemoryLog,
    Ports,
    Rendered,
    TaskSpec,
    TaskView,
)
from limonium.contract import Criteria

PAGE = "The company was founded by X in 1999."


class Script:
    """A renderer that returns the next of the contexts it was given."""

    name = "script@test"

    def __init__(self, *contexts: str) -> None:
        self._contexts = list(contexts)

    def render(self, view: TaskView, budget: int) -> Rendered:
        return Rendered(self._contexts.pop(0), 0)


class Corpus:
    name = "corpus@1"

    def __init__(self, clock: ManualClock) -> None:
        self._clock = clock

    def search(self, query: str) -> Sequence[Fetched]:
        self._clock.advance(7)

        return [Fetched(self.name, "https://example.org/a", "example.org", PAGE.encode(), wall_ms=3)]


def run(contexts: list[str], outputs: list[str]) -> tuple[Episode, Ports]:
    clock = ManualClock()
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=clock)
    spec = TaskSpec(task="task-1", question_text="Who founded the company?", criteria=Criteria(0, 1))
    episode = Episode.open(spec, ports, Harness(search=Corpus(clock), renderer=Script(*contexts)))

    for output in outputs:
        episode.context()
        episode.step(Completion(text=output, model="model@1", tokens_in=500, tokens_out=50, wall_ms=1_000))

    return episode, ports
