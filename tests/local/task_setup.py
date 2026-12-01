"""Tasks run over a running task on disk: shared by the tests of running tasks."""

from __future__ import annotations

from pathlib import Path

from end_to_end_cases import CASES
from running_setup import carried, harness

from limonium import Episode, ManualClock, TaskSpec
from limonium.contract import Criteria
from limonium.local import RunningTask

CASE = CASES[1]


def started(task: RunningTask) -> Episode:
    """Open the task of case 1 over ``task``."""
    spec = TaskSpec(f"task:{CASE.question}", CASE.question, Criteria(0, 1), parts=CASE.parts)

    return Episode.open(spec, task.ports(ManualClock()), harness(1))


def went_on(task: RunningTask) -> Episode:
    """Go on with the task of case 1 over ``task``."""
    return Episode.resume(task.ports(ManualClock()), harness(1))


def run(root: Path, steps: int) -> list[int]:
    """Run case 1 under ``root`` for ``steps`` steps, syncing after each, and return the generations."""
    with RunningTask(root, "acme") as task:
        episode = started(task)
        generations = []

        for _ in range(steps):
            carried(episode, 1, steps=1)
            generations.append(task.sync())

    return generations
