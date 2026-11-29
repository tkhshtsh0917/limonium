"""Choosing which quotes to show when not all of them fit.

Two ways are kept side by side so that they can be compared on the same logs. `ranked` is the plain
one: the most important quotes first, until the budget is used up. `greedy` counts what a quote adds:
the second quote for a claim is worth half the first, and a quote is taken for what it adds per token.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Candidate:
    """A quote that could be shown: the claim it bears on, what it weighs, what it costs, when it was anchored."""

    key: str
    claim: str
    weight: int
    cost: int
    seq: int


def ranked(candidates: Sequence[Candidate], budget: int) -> list[Candidate]:
    """Take the heaviest quotes first, the newer of two equals first, skipping what no longer fits."""
    chosen: list[Candidate] = []
    left = budget

    for candidate in sorted(candidates, key=lambda item: (-item.weight, -item.seq, item.key)):
        if candidate.cost <= left:
            chosen.append(candidate)
            left -= candidate.cost

    return chosen


def greedy(candidates: Sequence[Candidate], required: Sequence[str], budget: int) -> list[Candidate]:
    """Take the required quotes, then repeatedly the quote that adds the most per token and still fits.

    A quote adds its weight, halved once for every quote already taken for the same claim. The
    required quotes are taken even when they exceed the budget.
    """
    by_key = {candidate.key: candidate for candidate in candidates}
    chosen = [by_key[key] for key in required]
    taken = Counter(candidate.claim for candidate in chosen)
    left = budget - sum(candidate.cost for candidate in chosen)
    remaining = [candidate for candidate in candidates if candidate.key not in set(required)]

    while True:
        fitting = [
            candidate
            for candidate in remaining
            if candidate.cost <= left and candidate.weight >> taken[candidate.claim]
        ]

        if not fitting:
            return chosen

        best = fitting[0]

        for candidate in fitting[1:]:
            if _adds_more_per_token(candidate, best, taken):
                best = candidate

        chosen.append(best)
        remaining.remove(best)
        taken[best.claim] += 1
        left -= best.cost


def _adds_more_per_token(one: Candidate, other: Candidate, taken: Counter[str]) -> bool:
    # Gain per cost is compared by cross-multiplying, so that only integers are involved.
    gain_one, gain_other = one.weight >> taken[one.claim], other.weight >> taken[other.claim]
    left, right = gain_one * other.cost, gain_other * one.cost

    if left != right:
        return left > right

    return (one.seq, other.key) > (other.seq, one.key)
