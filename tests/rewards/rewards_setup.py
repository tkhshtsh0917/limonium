"""A small corpus and a task run over it by scripted outputs: shared by the tests of rewards."""

from __future__ import annotations

from collections.abc import Sequence

from limonium import Completion, Episode, Fetched, Harness, ManualClock, MemoryBlobStore, MemoryLog, Ports, TaskSpec
from limonium.contract import Criteria
from limonium.gates import NoDetection
from limonium.render import AppendOnly
from limonium.rewards import Labels, StepReward, Weights, rewards

QUESTION = "Who founded the company?"
URL = "https://example.org/a"
OTHER_URL = "https://example.net/b"
PAGE = "The company was founded by X in 1999. It moved to Osaka in 2005."
OTHER_PAGE = "X was born in Nagoya in 1960 and studied engineering."

SEARCH = '<search question="q1">company founder</search>'
FOUNDER = '<note question="q1">X founded the company.<support>founded by X in 1999</support></note>'
MOVE = "<note>It moved to Osaka.<support>moved to Osaka in 2005</support></note>"

ANSWER = '<answer cites="c1">X</answer>'
SHAPED = Weights(
    outcome=1_000, evidence=100, progress=10, cost=-1, searches=-5, repeated_searches=-50, vetoed_stops=-200
)


class Corpus:
    name = "corpus@1"

    def search(self, query: str) -> Sequence[Fetched]:
        if query == "company founder":
            return [Fetched(self.name, URL, "example.org", PAGE.encode())]

        if query == "mirror":
            return [Fetched(self.name, "https://example.com/mirror", "example.com", PAGE.encode())]

        if query == "who is X":
            return [Fetched(self.name, OTHER_URL, "example.net", OTHER_PAGE.encode())]

        return []


def run(*outputs: str) -> tuple[Episode, Ports]:
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock())
    harness = Harness(search=Corpus(), renderer=AppendOnly(), exhaustion=NoDetection())
    episode = Episode.open(TaskSpec("task-1", QUESTION, Criteria(0, 1)), ports, harness)

    for output in outputs:
        episode.context()
        episode.step(Completion(text=output, model="model@1"))

    return episode, ports


def earned(episode: Episode, ports: Ports, weights: Weights = SHAPED, labels: Labels | None = None) -> list[StepReward]:
    return rewards(episode.kernel.entries(), ports.blobs, weights, labels or Labels())


def quantities(episode: Episode, ports: Ports, term: str, labels: Labels | None = None) -> list[int]:
    return [step.quantities[term] for step in earned(episode, ports, labels=labels)]
