"""The records of search: questions and their closing, queries and what they returned, dead ends."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Closure:
    """The latest closing of a question."""

    outcome: str
    seq: int
    by_claims: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Question:
    """A question the task tries to answer, opened at `seq` during `step`."""

    text: str
    seq: int
    step: int
    parent: str | None = None
    closure: Closure | None = None


@dataclass(frozen=True, slots=True)
class Return:
    """What one issue of a query brought back: how many results, and how many new to the task."""

    seq: int
    step: int
    n_results: int
    n_new: int


@dataclass(frozen=True, slots=True)
class Issue:
    """One time a query was issued, and its results once they are in."""

    seq: int
    step: int
    for_question: str | None = None
    returned: Return | None = None


@dataclass(frozen=True, slots=True)
class Query:
    """A query, with every time it was issued, in order."""

    text: str
    tool: str
    issues: tuple[Issue, ...] = ()


@dataclass(frozen=True, slots=True)
class DeadEnd:
    """A question or a query that was found to lead nowhere."""

    reason_text: str
    seq: int
