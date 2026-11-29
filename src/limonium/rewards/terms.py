"""What a reward is made of: the weight of each term, what is known from outside the log, and what a step earned."""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass

from ..contract import norm_v1


@dataclass(frozen=True, slots=True)
class Weights:
    """What one unit of each term is worth. A weight of 0 turns a term off; a term that should cost gets a negative weight.

    `outcome` weighs the grade of the answer, `evidence` each source of the known evidence that
    comes to be quoted, `progress` each point the task moves forward, `cost` each unit the model
    call costs, `searches` each search, `repeated_searches` each search for a query issued before,
    and `vetoed_stops` each request to stop that was turned down.
    """

    outcome: int = 1
    evidence: int = 0
    progress: int = 0
    cost: int = 0
    searches: int = 0
    repeated_searches: int = 0
    vetoed_stops: int = 0


@dataclass(frozen=True, slots=True)
class Labels:
    """What is known about a task from outside its log.

    `grade` gives the committed answer a number of points. `evidence` holds the URLs of the sources
    that are known to bear on the task.
    """

    grade: Callable[[str], int] | None = None
    evidence: Collection[str] = ()


@dataclass(frozen=True, slots=True)
class StepReward:
    """What a step earned: the quantity of every term, each quantity times its weight, and their sum."""

    step: int
    reward: int
    quantities: Mapping[str, int]
    terms: Mapping[str, int]


DEFAULT_WEIGHTS = Weights()


NO_LABELS = Labels()


def exact_match(*answers: str) -> Callable[[str], int]:
    """Return a grade of 1 for an answer that equals one of ``answers`` once both are normalized, and 0 otherwise."""
    accepted = {norm_v1(answer) for answer in answers}

    return lambda answer: int(norm_v1(answer) in accepted)
