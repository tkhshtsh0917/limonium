"""How a task is shown to a model: what a renderer may look at, what it returns, and the detector it is told by."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from ..contract import CanonicalValue, Entry, State
from .stores import BlobStore


@dataclass(frozen=True, slots=True)
class TaskView:
    """What a renderer may look at: the state of a task, its log so far, and its blobs.

    `exhausted` holds the open questions whose search was found to have run dry.
    """

    state: State
    entries: Sequence[Entry]
    blobs: BlobStore
    exhausted: frozenset[str] = frozenset()


class Exhaustion(Protocol):
    """Tells for which questions the search has run dry. The same view and steps give the same answer."""

    @property
    def name(self) -> str:
        """The detector's name and version, as in ``rate@0``."""
        ...

    def exhausted(self, view: TaskView, step: int, max_steps: int) -> frozenset[str]:
        """Return the open questions found exhausted as step ``step`` of at most ``max_steps`` begins."""
        ...


@dataclass(frozen=True, slots=True)
class Rendered:
    """A context for the model, with an estimate of its length in tokens.

    `memo` is what the renderer wants to find again at its next render. It is recorded with the
    view, so a renderer that remembers something is still a function of the log.
    """

    text: str
    tokens: int
    memo: CanonicalValue | None = None


class Renderer(Protocol):
    """Builds the context a model sees from a task. The same view and budget give the same text."""

    @property
    def name(self) -> str:
        """The renderer's name and version, as in ``ledger@0``."""
        ...

    def render(self, view: TaskView, budget: int) -> Rendered:
        """Return the context for ``view`` within ``budget`` tokens."""
        ...
