"""Criteria: how much evidence makes a claim citable in a task.

The criteria are recorded when a task opens, so a log can be checked without any other input.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from .canonical import CanonicalValue

# The tier of an anchored quote taken as it was proposed, before any judge has looked at it.
ANCHOR_TIER = 0
# The tiers a judge may state: 1 for a frozen model, 2 for a language model.
JUDGE_TIERS = (1, 2)

_MEMBERS = frozenset({"required_tier", "min_sources"})


@dataclass(frozen=True, slots=True)
class Criteria:
    """When a verdict counts, and how much support a citable claim needs.

    `required_tier` is the lowest tier whose verdict counts: 0 takes an anchored quote as it was
    proposed, 1 needs the verdict of a frozen model, 2 that of a language model. `min_sources` is the
    number of independent sites that must carry entailing evidence.

    Raises:
        ValueError: if the tier is unknown or `min_sources` is not a positive integer.
    """

    required_tier: int
    min_sources: int

    def __post_init__(self) -> None:
        tiers = (ANCHOR_TIER, *JUDGE_TIERS)

        if not _is_integer(self.required_tier) or self.required_tier not in tiers:
            raise ValueError(f"required_tier must be one of {tiers}, got {self.required_tier!r}")

        if not _is_integer(self.min_sources) or self.min_sources < 1:
            raise ValueError(f"min_sources must be a positive integer, got {self.min_sources!r}")


def criteria_from(value: object) -> Criteria:
    """Read criteria from the value a log records.

    Raises:
        ValueError: if the value is not an object with exactly the members of `Criteria`, or a
            member is out of range.
    """
    if not isinstance(value, Mapping) or set(value) != _MEMBERS:
        raise ValueError(f"criteria must have exactly the members {sorted(_MEMBERS)}")

    return Criteria(required_tier=value["required_tier"], min_sources=value["min_sources"])


def criteria_value(criteria: Criteria) -> dict[str, CanonicalValue]:
    """Return the value that records ``criteria`` in a log."""
    return {"required_tier": criteria.required_tier, "min_sources": criteria.min_sources}


def _is_integer(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)
