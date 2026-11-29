"""Quote selection: where the greedy choice stops, and how it decides between equals."""

from __future__ import annotations

from select_setup import keys, quote

from limonium.render.select import greedy


def test_greedy_stops_taking_quotes_for_a_claim_when_they_add_nothing() -> None:
    light = [quote(f"light {seq}", claim="c1", weight=1, seq=seq) for seq in (1, 2)]
    heavy = [quote(f"heavy {seq}", claim="c2", weight=4, seq=seq) for seq in (1, 2, 3, 4)]

    # A claim that weighs 4 has three quotes that add something (4, 2, 1); one that weighs 1 has one.
    assert sorted(keys(greedy(light + heavy, required=[], budget=1_000))) == [
        "heavy 2",
        "heavy 3",
        "heavy 4",
        "light 2",
    ]


def test_greedy_takes_the_newer_of_two_quotes_that_add_the_same() -> None:
    candidates = [quote("old", claim="c1", seq=1), quote("new", claim="c2", seq=2)]

    assert keys(greedy(candidates, required=[], budget=10)) == ["new"]


def test_greedy_decides_between_quotes_equal_in_all_else_by_their_keys() -> None:
    candidates = [quote("b", claim="c1"), quote("a", claim="c2")]

    assert keys(greedy(candidates, required=[], budget=10)) == ["a"]
    assert keys(greedy(candidates[::-1], required=[], budget=10)) == ["a"]


def test_greedy_skips_a_quote_that_does_not_fit_and_goes_on() -> None:
    candidates = [quote("long", claim="c1", cost=30), quote("short", claim="c2", weight=1, cost=5)]

    assert keys(greedy(candidates, required=[], budget=10)) == ["short"]


def test_greedy_takes_nothing_without_a_budget() -> None:
    assert greedy([quote("a")], required=[], budget=0) == []
