"""Tasks to keep in a store, carried out over the fixed corpus: shared by the tests of tasks on disk and in buckets."""

from __future__ import annotations

from end_to_end_cases import CASES
from world import drive, open_task, scripted

from limonium import Episode, Ports
from limonium.render import Ledger


def finished(index: int) -> tuple[Episode, Ports]:
    """Return the task of case ``index``, carried to its end by its scripted policy."""
    case = CASES[index]
    episode, ports = open_task(case.question, *case.parts, renderer=Ledger(), max_steps=len(case.outputs))

    drive(episode, scripted(case.outputs))

    return episode, ports


def started(index: int, steps: int) -> tuple[Episode, Ports, list[str]]:
    """Return the task of case ``index`` after ``steps`` steps, with the outputs that are still to come."""
    case = CASES[index]
    episode, ports = open_task(case.question, *case.parts, renderer=Ledger(), max_steps=len(case.outputs))
    outputs = list(case.outputs)
    policy = scripted(outputs[:steps])

    for _ in range(steps):
        episode.step(policy(episode.context()))

    return episode, ports, outputs[steps:]
