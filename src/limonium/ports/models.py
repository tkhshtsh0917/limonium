"""What a model hands back, the advisers that a harness may ask about a stop or a search, and the writer of notes."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Protocol

from ..contract import CanonicalValue
from .rendering import TaskView


@dataclass(frozen=True, slots=True)
class Completion:
    """What a model returned for a context, and what producing it took.

    `text` is everything the model wrote, with any thinking it wrote out. Where a chat template
    opens the model's turn itself, as with ``<think>``, the caller puts that opening back in front
    of what the model continued it with: without it, the thinking cannot be told from the rest.
    `tokens_in` counts the whole input, and `tokens_cached` the part of it that was read from a cache.
    """

    text: str
    model: str
    tokens_in: int = 0
    tokens_cached: int = 0
    tokens_out: int = 0
    wall_ms: int = 0
    params: Mapping[str, CanonicalValue] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Advice:
    """What an adviser was asked, as the text its model was given, and what the model returned."""

    prompt: str
    completion: Completion


class StopAdviser(Protocol):
    """Says something about an answer the policy wants to end the task with. What it says is recorded only."""

    @property
    def name(self) -> str:
        """The adviser's name and version, as in ``sufficiency@1``."""
        ...

    def advise(self, view: TaskView, answer: str, cited: Sequence[str]) -> Advice:
        """Advise on ``answer``, which cites the claims ``cited`` (those of its references that are known)."""
        ...


class SearchAdviser(Protocol):
    """Says something about a search the policy wants to issue. What it says is recorded only."""

    @property
    def name(self) -> str:
        """The adviser's name and version, as in ``usefulness@1``."""
        ...

    def advise(self, view: TaskView, query: str, question: str | None) -> Advice:
        """Advise on searching for ``query``, for the question ``question`` if the search names one."""
        ...


class StateWriter(Protocol):
    """Writes, after a step, what the task has found out and what is still open. Its notes may be shown to the policy."""

    @property
    def name(self) -> str:
        """The writer's name and version, as in ``beliefs@1``."""
        ...

    def write(self, view: TaskView) -> Advice:
        """Return the notes on ``view``, as the text the writer's model was given and what it returned."""
        ...
