"""Where a claim or a question can stand."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ClaimStatus(StrEnum):
    """Where a claim stands. The first status that applies, in this order, is the claim's status."""

    RETRACTED = "retracted"
    STALE = "stale"
    CONTESTED = "contested"
    SUPPORTED = "supported"
    REFUTED = "refuted"
    ANCHORED = "anchored"
    NOTED = "noted"


@dataclass(frozen=True, slots=True)
class ClaimStanding:
    """The status of a claim. `tier` is set for a supported claim: the highest tier that suffices."""

    status: ClaimStatus
    tier: int | None = None


class QuestionStatus(StrEnum):
    """Where a question stands. An answered question becomes unsettled when its claims stop being citable."""

    OPEN = "open"
    ANSWERED = "answered"
    UNSETTLED = "unsettled"
    ABANDONED = "abandoned"
    MERGED = "merged"


@dataclass(frozen=True, slots=True)
class QuestionStanding:
    """The status of a question and how the search for it is going.

    `attempts` counts the queries issued for the question. `steps_without_progress` counts the steps
    since one of them last returned a document new to the task, or since the question was opened.
    """

    status: QuestionStatus
    attempts: int
    steps_without_progress: int
