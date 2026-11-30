"""A writer of notes that says what it saw: shared by the tests of the episode and of the renderer that shows its notes."""

from __future__ import annotations

from collections.abc import Sequence

from end_to_end_cases import CASES
from world import KeywordSearch, Library, drive, scripted

from limonium import Completion, Episode, ManualClock, MemoryBlobStore, MemoryLog, Ports, TaskSpec, TaskView
from limonium.contract import Criteria, OpType
from limonium.episode import Harness
from limonium.gates import WindowDetection
from limonium.ports import Advice, Renderer
from limonium.render import BeliefFreeform


class Counting:
    """Writes how many searches the task has issued so far, and remembers the steps it was asked after."""

    name = "counting@1"

    def __init__(self) -> None:
        self.steps: list[int] = []

    def write(self, view: TaskView) -> Advice:
        self.steps.append(max(entry.op.step for entry in view.entries))
        searches = sum(entry.op.type is OpType.QUERY_ISSUED for entry in view.entries)

        return Advice(
            "What is known?", Completion(f"{searches} searches so far; c1 may be cited.", "writer@1", 9, 0, 4)
        )


def noted(
    writer: Counting | None, renderer: Renderer | None = None, outputs: Sequence[str] | None = None
) -> tuple[Episode, Ports]:
    """Carry case 1 to its end with ``writer``, by its scripted outputs or by ``outputs``."""
    case = CASES[1]
    written = list(case.outputs if outputs is None else outputs)
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock())
    harness = Harness(
        KeywordSearch(),
        renderer or BeliefFreeform(),
        Library(),
        len(written),
        exhaustion=WindowDetection(),
        state_writer=writer,
    )
    episode = Episode.open(
        TaskSpec(f"task:{case.question}", case.question, Criteria(0, 1), parts=case.parts), ports, harness
    )

    drive(episode, scripted(written))

    return episode, ports
