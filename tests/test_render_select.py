"""Choosing quotes: the plain ranking, and the greedy choice that counts what each quote adds."""

from __future__ import annotations

from collections.abc import Sequence

from limonium.render.select import Candidate, greedy, ranked


def quote(key: str, *, claim: str = "c1", weight: int = 4, cost: int = 10, seq: int = 1) -> Candidate:
    return Candidate(key, claim, weight, cost, seq)


def keys(chosen: Sequence[Candidate]) -> list[str]:
    return [candidate.key for candidate in chosen]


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
