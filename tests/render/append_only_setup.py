"""A one-page corpus and an episode over it: shared by the tests of the append-only renderer."""

from __future__ import annotations

from collections.abc import Sequence

from limonium import Completion, Episode, Fetched, Harness, ManualClock, MemoryBlobStore, MemoryLog, Ports, TaskSpec
from limonium.contract import Criteria, QuoteLimits
from limonium.render import AppendOnly

QUESTION = "Who founded the company?"
PAGE = "The company was founded by X in 1999. It moved to Osaka in 2005."
URL = "https://example.org/a"
NOTE = "<note>The company was founded by X.<support>founded by X in 1999</support></note>"


class Corpus:
    name = "corpus@1"

    def search(self, query: str) -> Sequence[Fetched]:
        if query != "company founder":
            return []

        return [Fetched(self.name, URL, "example.org", PAGE.encode())]


def open_episode(*, budget: int = 8_000, quote_limits: QuoteLimits | None = None) -> Episode:
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock())
    spec = TaskSpec("task-1", QUESTION, Criteria(0, 1), quote_limits=quote_limits or QuoteLimits())
    harness = Harness(search=Corpus(), renderer=AppendOnly(), context_tokens=budget)

    return Episode.open(spec, ports, harness)


def take(episode: Episode, *outputs: str) -> None:
    for output in outputs:
        episode.context()
        episode.step(Completion(text=output, model="model@1"))
