"""Candidates made in one line, and the keys of a selection: shared by the tests of quote selection."""

from __future__ import annotations

from collections.abc import Sequence

from limonium.render.select import Candidate


def quote(key: str, *, claim: str = "c1", weight: int = 4, cost: int = 10, seq: int = 1) -> Candidate:
    return Candidate(key, claim, weight, cost, seq)


def keys(chosen: Sequence[Candidate]) -> list[str]:
    return [candidate.key for candidate in chosen]
