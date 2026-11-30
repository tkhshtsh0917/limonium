"""Advisers that answer the same each time and remember what they were asked: shared by the tests of advice."""

from __future__ import annotations

from collections.abc import Sequence

from end_to_end_cases import CASES
from world import KeywordSearch, Library, drive, scripted

from limonium import Completion, Episode, ManualClock, MemoryBlobStore, MemoryLog, Ports, TaskSpec, TaskView
from limonium.contract import Criteria
from limonium.episode import Advisers, Harness
from limonium.gates import WindowDetection
from limonium.ports import Advice
from limonium.render import Ledger


class Sufficiency:
    """Says that an answer may stop the task, and notes which claims it was shown as cited."""

    name = "sufficiency@1"

    def __init__(self) -> None:
        self.asked: list[tuple[int, str, list[str]]] = []

    def advise(self, view: TaskView, answer: str, cited: Sequence[str]) -> Advice:
        self.asked.append((len(view.entries), answer, list(cited)))
        completion = Completion("sufficient 830", "judge@1", tokens_in=12, tokens_out=2, params={"top_k_milli": 1000})

        return Advice(f"Does {answer!r} settle it?", completion)


class Usefulness:
    """Says that every search is worth issuing, and notes what it was asked about."""

    name = "usefulness@1"

    def __init__(self) -> None:
        self.asked: list[tuple[str, str | None]] = []

    def advise(self, view: TaskView, query: str, question: str | None) -> Advice:
        self.asked.append((query, question))

        return Advice(f"Search {query!r}?", Completion("useful", "judge@1", tokens_in=8, tokens_out=1))


def advised(index: int, advisers: Advisers, outputs: Sequence[str] | None = None) -> tuple[Episode, Ports]:
    """Carry case ``index`` to its end, with ``advisers``, by its scripted outputs or by ``outputs``."""
    case = CASES[index]
    written = list(case.outputs if outputs is None else outputs)
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock())
    harness = Harness(
        KeywordSearch(), Ledger(), Library(), len(written), exhaustion=WindowDetection(), advisers=advisers
    )
    spec = TaskSpec(f"task:{case.question}", case.question, Criteria(0, 1), parts=case.parts)
    episode = Episode.open(spec, ports, harness)

    drive(episode, scripted(written))

    return episode, ports
