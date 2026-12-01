"""Tasks whose process stops at a chosen entry and that another process goes on with: shared by the tests of resuming."""

from __future__ import annotations

from collections.abc import Sequence

from advice_setup import Sufficiency, Usefulness
from end_to_end_cases import CASES
from notes_setup import Counting
from world import KeywordSearch, Library

from limonium import Completion, Episode, ManualClock, MemoryBlobStore, MemoryLog, Ports, TaskSpec
from limonium.calls import is_policy_call
from limonium.contract import Criteria, Entry
from limonium.episode import Advisers, Harness
from limonium.gates import WindowDetection
from limonium.ports import Advice
from limonium.render import BeliefFreeform

CASE = CASES[1]
SCORED = Advice("Which query is best?", Completion("the second", "scorer@1", tokens_in=9, tokens_out=2))


class Stopped(Exception):
    """The process that wrote the log stopped."""


class Dying(MemoryLog):
    """A log whose process stops when it is about to write past ``last``."""

    def __init__(self, last: int) -> None:
        super().__init__()
        self._last = last

    def append(self, entry: Entry) -> None:
        if entry.seq > self._last:
            raise Stopped(entry.seq)

        super().append(entry)


def harness(max_steps: int = len(CASE.outputs)) -> Harness:
    advisers = Advisers(stop=Sufficiency(), search=Usefulness())

    return Harness(
        KeywordSearch(),
        BeliefFreeform(),
        Library(),
        max_steps,
        exhaustion=WindowDetection(),
        advisers=advisers,
        state_writer=Counting(),
    )


def drive(episode: Episode) -> None:
    """Carry the task on to its end, by the outputs not used yet, recording a call of its own around every step."""
    used = sum(is_policy_call(entry) for entry in episode.kernel.entries())
    outputs = [*CASE.outputs[used:], *["Thinking."] * len(CASE.outputs)]

    for output in outputs:
        if episode.done:
            return

        episode.record_helper("score.queries", SCORED, "scorer@1")
        episode.context()
        episode.record_helper("check.context", SCORED, "checker@1")
        episode.step(Completion(text=output, model="script@1"))


def stopped_at(last: int, max_steps: int = len(CASE.outputs)) -> tuple[Sequence[Entry], Ports]:
    """Carry the task until its process stops before writing past entry ``last``. Return the log and the ports."""
    blobs = MemoryBlobStore()
    ports = Ports(log=Dying(last), blobs=blobs, clock=ManualClock())
    spec = TaskSpec(f"task:{CASE.question}", CASE.question, Criteria(0, 1), parts=CASE.parts)

    try:
        drive(Episode.open(spec, ports, harness(max_steps)))
    except Stopped:
        pass

    return ports.log.entries(), ports


def resumed(entries: Sequence[Entry], ports: Ports, max_steps: int = len(CASE.outputs)) -> Episode:
    """Go on with the task of ``entries`` in another process, with the same blobs."""
    resumed_ports = Ports(log=MemoryLog(entries), blobs=ports.blobs, clock=ManualClock())

    return Episode.resume(resumed_ports, harness(max_steps))


def whole_length() -> int:
    """Return how many entries the task writes when its process does not stop."""
    entries, _ = stopped_at(10**6)

    return len(entries)


def first_step_begins() -> int:
    """Return the position of the first entry of the first step, when the process does not stop."""
    entries, _ = stopped_at(10**6)

    return next(entry.seq for entry in entries if entry.op.step == 1)
