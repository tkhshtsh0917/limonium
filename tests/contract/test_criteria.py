"""Criteria: only well-formed criteria exist, and they survive the value a log records."""

from __future__ import annotations

import pytest

from limonium.contract import Criteria, criteria_from, criteria_value


@pytest.mark.parametrize("required_tier", [0, 1, 2])
def test_criteria_survive_the_value_a_log_records(required_tier: int) -> None:
    criteria = Criteria(required_tier=required_tier, min_sources=3)

    assert criteria_from(criteria_value(criteria)) == criteria


@pytest.mark.parametrize(
    ("required_tier", "min_sources"),
    [(3, 1), (-1, 1), (True, 1), (1, 0), (1, True), ("1", 1), (1, 1.0)],
)
def test_criteria_out_of_range_are_rejected(required_tier: object, min_sources: object) -> None:
    with pytest.raises(ValueError):
        Criteria(required_tier=required_tier, min_sources=min_sources)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "value",
    [
        {"required_tier": 1},
        {"required_tier": 1, "min_sources": 1, "note": "x"},
        [1, 1],
        None,
    ],
)
def test_a_value_with_other_members_is_not_criteria(value: object) -> None:
    with pytest.raises(ValueError):
        criteria_from(value)
