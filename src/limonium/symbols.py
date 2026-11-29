"""Symbols: the short names by which a model refers to the claims and questions of a task.

A context shows `c3` and `q2`, never a digest, and a model's output refers to them the same way.
Symbols number the items in the order they were recorded. Nothing is ever removed from a task, so a
symbol keeps its meaning for as long as the task lasts.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from .contract import State


@dataclass(frozen=True, slots=True)
class Symbols:
    """The symbols of a task at one moment, readable in both directions."""

    claims: dict[str, str]
    questions: dict[str, str]
    hypotheses: dict[str, str]

    @classmethod
    def of(cls, state: State) -> Symbols:
        """Return the symbols of everything ``state`` holds."""
        return cls(
            claims=_numbered("c", state.claims),
            questions=_numbered("q", state.questions),
            hypotheses=_numbered("h", state.hypotheses),
        )

    def names(self) -> dict[str, str]:
        """Return the symbol of every identifier."""
        tables = (self.claims, self.questions, self.hypotheses)

        return {identifier: symbol for table in tables for symbol, identifier in table.items()}


def _numbered(prefix: str, identifiers: Iterable[str]) -> dict[str, str]:
    return {f"{prefix}{number}": identifier for number, identifier in enumerate(identifiers, start=1)}
