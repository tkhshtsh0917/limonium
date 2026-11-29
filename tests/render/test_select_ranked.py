"""Quote selection: the ranked choice takes the heaviest and newest quotes that fit."""

from __future__ import annotations

from select_setup import keys, quote

from limonium.render.select import ranked


def test_ranked_takes_the_heaviest_quote_first() -> None:
    candidates = [quote("light", weight=1, seq=2), quote("heavy", weight=4, seq=1)]

    assert keys(ranked(candidates, budget=10)) == ["heavy"]


def test_ranked_takes_the_newer_of_two_equally_heavy_quotes() -> None:
    candidates = [quote("old", seq=1), quote("new", seq=2)]

    assert keys(ranked(candidates, budget=10)) == ["new"]


def test_ranked_decides_between_quotes_equal_in_all_else_by_their_keys() -> None:
    assert keys(ranked([quote("b"), quote("a")], budget=10)) == ["a"]


def test_ranked_skips_a_quote_that_does_not_fit_and_goes_on() -> None:
    candidates = [quote("long", weight=4, cost=30), quote("short", weight=1, cost=5)]

    assert keys(ranked(candidates, budget=10)) == ["short"]


def test_ranked_fills_the_budget_exactly() -> None:
    candidates = [quote("a", seq=3), quote("b", seq=2), quote("c", seq=1)]

    assert keys(ranked(candidates, budget=20)) == ["a", "b"]


def test_ranked_takes_nothing_without_a_budget() -> None:
    assert ranked([quote("a")], budget=0) == []
