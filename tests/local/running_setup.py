"""Tasks carried out over a log kept in a file: shared by the tests of running logs."""

from __future__ import annotations

from pathlib import Path

from end_to_end_cases import CASES
from world import KeywordSearch, Library, scripted

from limonium import Episode, ManualClock, MemoryBlobStore, Ports, TaskSpec
from limonium.contract import Criteria
from limonium.episode import Harness
from limonium.gates import WindowDetection
from limonium.local import FileLog
from limonium.render import Ledger


def harness(index: int) -> Harness:
    return Harness(KeywordSearch(), Ledger(), Library(), len(CASES[index].outputs), exhaustion=WindowDetection())


def opened(index: int, log: FileLog) -> tuple[Episode, Ports]:
    """Open the task of case ``index`` over ``log``."""
    case = CASES[index]
    ports = Ports(log=log, blobs=MemoryBlobStore(), clock=ManualClock())
    spec = TaskSpec(f"task:{case.question}", case.question, Criteria(0, 1), parts=case.parts)

    return Episode.open(spec, ports, harness(index)), ports


def carried(episode: Episode, index: int, steps: int | None = None) -> None:
    """Carry the task of case ``index`` forward by ``steps`` steps of its scripted outputs, or to its end."""
    outputs = CASES[index].outputs
    policy = scripted(outputs[episode.kernel.step :])

    for _ in range(len(outputs) - episode.kernel.step if steps is None else steps):
        episode.step(policy(episode.context()))


def lines_of(path: Path) -> list[bytes]:
    return path.read_bytes().split(b"\n")[:-1]


def written(path: Path, steps: int = 2) -> list[bytes]:
    """Write the log of case 1 after ``steps`` steps to ``path``, and return its lines."""
    with FileLog(path) as log:
        episode, _ = opened(1, log)
        carried(episode, 1, steps=steps)

    return lines_of(path)
