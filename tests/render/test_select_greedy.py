"""Quote selection: the greedy choice takes what adds most for each token."""

from __future__ import annotations

from select_setup import keys, quote

from limonium.render.select import greedy


def test_greedy_takes_the_required_quotes_even_beyond_the_budget() -> None:
    candidates = [quote("needed", cost=30), quote("other", cost=5)]

    assert keys(greedy(candidates, required=["needed"], budget=10)) == ["needed"]


def test_greedy_takes_a_required_quote_once() -> None:
    assert keys(greedy([quote("needed")], required=["needed"], budget=1_000)) == ["needed"]


def test_greedy_counts_the_required_quotes_against_the_budget() -> None:
    candidates = [
        quote("needed", claim="c1", cost=10),
        quote("fits", claim="c2", cost=5),
        quote("too long", claim="c3", cost=6),
    ]

    assert keys(greedy(candidates, required=["needed"], budget=15)) == ["needed", "fits"]


def test_greedy_takes_first_the_quote_that_adds_more_for_each_token() -> None:
    candidates = [quote("long", claim="c1", cost=10, seq=2), quote("short", claim="c2", cost=5, seq=1)]

    assert keys(greedy(candidates, required=[], budget=15)) == ["short", "long"]


def test_greedy_compares_what_quotes_add_without_rounding() -> None:
    # 4 for 3 tokens is more than 1 for 1 token, though both round down to 1.
    candidates = [
        quote("heavy", claim="c1", weight=4, cost=3, seq=1),
        quote("light", claim="c2", weight=1, cost=1, seq=2),
    ]

    assert keys(greedy(candidates, required=[], budget=3)) == ["heavy"]


def test_greedy_values_a_second_quote_for_a_claim_at_half_the_first() -> None:
    candidates = [
        quote("first", claim="c1", cost=10, seq=3),
        quote("second", claim="c1", cost=10, seq=2),
        quote("for another claim", claim="c2", cost=15, seq=1),
    ]

    # Once "first" is taken, "second" adds 2 for 10 tokens and the other 4 for 15.
    assert keys(greedy(candidates, required=[], budget=25)) == ["first", "for another claim"]


def test_greedy_counts_a_required_quote_as_taken_for_its_claim() -> None:
    candidates = [
        quote("needed", claim="c1", cost=10),
        quote("second", claim="c1", cost=10),
        quote("for another claim", claim="c2", cost=15),
    ]

    assert keys(greedy(candidates, required=["needed"], budget=25)) == ["needed", "for another claim"]
