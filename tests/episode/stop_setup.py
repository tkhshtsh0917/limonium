"""A task with one part, an episode over it and the vetoes in its log: shared by the tests of stopping."""

from __future__ import annotations

from collections.abc import Sequence

from helpers import fields

from limonium import (
    Completion,
    Episode,
    Exhaustion,
    Fetched,
    Harness,
    ManualClock,
    MemoryBlobStore,
    MemoryLog,
    Ports,
    TaskSpec,
)
from limonium.contract import Criteria, OpType
from limonium.gates import WindowDetection
from limonium.render import Ledger

TASK = "task-1"
QUESTION = "Who founded the company?"
PART = "When was it founded?"
URL = "https://example.org/a"
PAGE = "The company was founded by X in 1999. It moved to Osaka in 2005."
RIVAL_PAGE = "Some say the company was founded by Y in 2001, not by X."

SEARCH = '<search question="q1">company founder</search>'
FOUNDER = '<note question="q1">X founded the company.<support>founded by X in 1999</support></note>'
ANSWER = '<answer cites="c1">X</answer>'


class Corpus:
    name = "corpus@1"

    def search(self, query: str) -> Sequence[Fetched]:
        if query == "company founder":
            return [Fetched(self.name, URL, "example.org", PAGE.encode())]

        if query == "founder dispute":
            return [Fetched(self.name, "https://example.com/c", "example.com", RIVAL_PAGE.encode())]

        if query.startswith("archive"):
            return [Fetched(self.name, f"https://example.net/{query[8:]}", "example.net", f"Archive {query}.".encode())]

        return []


def open_episode(
    *parts: str, exhaustion: Exhaustion | None = None, max_steps: int = 16, max_vetoes: int = 2
) -> tuple[Episode, Ports]:
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock())
    spec = TaskSpec(TASK, QUESTION, Criteria(0, 1), settings={"run": "test"}, parts=parts)
    harness = Harness(
        search=Corpus(),
        renderer=Ledger(),
        max_steps=max_steps,
        max_vetoes=max_vetoes,
        exhaustion=exhaustion or WindowDetection(),
    )

    return Episode.open(spec, ports, harness), ports


def take(episode: Episode, *outputs: str) -> None:
    for output in outputs:
        episode.context()
        episode.step(Completion(text=output, model="model@1"))


def vetoes(episode: Episode) -> list[list[str]]:
    vetoed = [entry.op for entry in episode.kernel.entries() if entry.op.type is OpType.STOP_VETOED]

    return [fields(op)["reasons"] for op in vetoed]
