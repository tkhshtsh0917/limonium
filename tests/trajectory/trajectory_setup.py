"""A task with one part, run by scripted outputs and written out: shared by the tests of trajectories."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from helpers import plain

from limonium import Completion, Episode, Fetched, Harness, ManualClock, MemoryBlobStore, MemoryLog, Ports, TaskSpec
from limonium.accounting import usage
from limonium.contract import Criteria
from limonium.gates import WindowDetection
from limonium.render import Ledger
from limonium.rewards import Labels, Weights, exact_match, rewards
from limonium.trajectory import trajectory

QUESTION = "誰が会社を創業したか？"
PART = "When was it founded?"
URL = "https://example.org/a"
PAGE = "The company was founded by X in 1999. It moved to Osaka in 2005."
SEARCH = '<search question="q1">company founder</search>'
FOUNDER = '<note question="q1">X founded the company.<support>founded by X in 1999</support></note>'

WEIGHTS = Weights(outcome=1_000, progress=10, cost=-1)
LABELS = Labels(grade=exact_match("X"))


class Corpus:
    name = "corpus@1"

    def search(self, query: str) -> Sequence[Fetched]:
        return [Fetched(self.name, URL, "example.org", PAGE.encode())] if query == "company founder" else []


def run(*outputs: str) -> tuple[Episode, Ports, list[str]]:
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock())
    harness = Harness(search=Corpus(), renderer=Ledger(), exhaustion=WindowDetection())
    episode = Episode.open(TaskSpec("task-1", QUESTION, Criteria(0, 1), parts=[PART]), ports, harness)
    contexts = []

    for output in outputs:
        contexts.append(episode.context())
        episode.step(Completion(text=output, model="model@1"))

    return episode, ports, contexts


def written(episode: Episode, ports: Ports, branch: str = "") -> list[Any]:
    """The trajectory of ``episode`` as plain data, for comparing with what a test expects."""
    entries = episode.kernel.entries()
    earned = rewards(entries, ports.blobs, WEIGHTS, LABELS)

    return [plain(record) for record in trajectory(entries, ports.blobs, earned, usage(entries, ports.blobs), branch)]
