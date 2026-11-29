"""A small corpus, an episode over it and ways to read its log: shared by the tests of the episode."""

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
    SourceNotFound,
    TaskSpec,
    TaskView,
)
from limonium.contract import ClaimStatus, Criteria, OpType, claim_standings
from limonium.symbols import Symbols

START = 1_764_403_200_000
QUESTION = "Who founded the company?"
PAGE = "The company was founded by X in 1999. It moved to Osaka in 2005."
OTHER_PAGE = "X was born in Nagoya in 1960 and studied engineering."
MODEL = "model@1"


class Corpus:
    """A search tool over a fixed table of queries. Each search takes seven milliseconds."""

    name = "corpus@1"

    def __init__(self, clock: ManualClock) -> None:
        self._clock = clock
        self._answers = {
            "company founder": [("https://example.org/a", "example.org", PAGE)],
            "who is X": [
                ("https://other.example/x", "other.example", OTHER_PAGE),
                ("https://example.org/a", "example.org", PAGE),
            ],
        }

    def search(self, query: str) -> Sequence[Fetched]:
        self._clock.advance(7)

        return [Fetched(self.name, url, site, text.encode()) for url, site, text in self._answers.get(query, [])]


class Shelf:
    """A fetch tool that holds one document."""

    name = "shelf@1"

    def fetch(self, url: str) -> Fetched:
        if url != "https://other.example/x":
            raise SourceNotFound(url)

        return Fetched(self.name, url, "other.example", OTHER_PAGE.encode())


class Outline:
    """A renderer that lists the claims with their symbols and status, then every text fetched so far."""

    name = "outline@test"

    def render(self, view: TaskView, budget: int) -> Rendered:
        names = Symbols.of(view.state).names()
        standings = claim_standings(view.state)
        lines = [f"entries: {len(view.entries)}"]
        lines += [
            f"{names[claim]} [{standings[claim].status.value}] {view.state.claims[claim].text}"
            for claim in view.state.claims
        ]
        lines += [view.blobs.get(text_blob).decode() for text_blob in view.state.texts]
        text = "\n".join(lines)

        return Rendered(text, len(text) // 4)


def open_episode(*, max_steps: int = 8, with_shelf: bool = True) -> tuple[Episode, Ports]:
    clock = ManualClock(START)
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=clock)
    spec = TaskSpec(task="task-1", question_text=QUESTION, criteria=Criteria(required_tier=0, min_sources=1))
    harness = Harness(
        search=Corpus(clock), renderer=Outline(), fetch=Shelf() if with_shelf else None, max_steps=max_steps
    )

    return Episode.open(spec, ports, harness), ports


def take(episode: Episode, *outputs: str) -> None:
    for output in outputs:
        episode.context()
        episode.step(Completion(text=output, model=MODEL, tokens_in=120, tokens_cached=80, tokens_out=30, wall_ms=900))


def types(episode: Episode, *, since: int = 0) -> list[OpType]:
    return [entry.op.type for entry in episode.kernel.entries()[since:]]


def rejections(episode: Episode) -> list[tuple[object, object]]:
    rejected = [entry.op for entry in episode.kernel.entries() if entry.op.type is OpType.PROPOSAL_REJECTED]

    return [(op.body["kind"], op.body["reason_code"]) for op in rejected]


def statuses(episode: Episode) -> list[ClaimStatus]:
    return [standing.status for standing in claim_standings(episode.kernel.state).values()]


NOTE = '<note as="n1">The company was founded by X.<support>founded by X in 1999</support></note>'
