"""Rewards: what a step is charged for its call, its searches and its stops."""

from __future__ import annotations

from rewards_setup import FOUNDER, SEARCH, SHAPED, earned, quantities, run

from limonium.accounting import Prices, usage
from limonium.rewards import rewards


def test_a_step_is_charged_what_its_model_call_cost() -> None:
    episode, ports = run(SEARCH, FOUNDER, "Thinking.")
    calls = usage(episode.kernel.entries(), ports.blobs).calls

    assert quantities(episode, ports, "cost") == [call.cost for call in calls]
    assert [step.terms["cost"] for step in earned(episode, ports)] == [-call.cost for call in calls]


def test_the_cost_follows_the_prices_it_is_computed_with() -> None:
    episode, ports = run(SEARCH, FOUNDER)
    entries = episode.kernel.entries()
    cheap = rewards(entries, ports.blobs, SHAPED, prices=Prices(uncached=2, output=3))

    assert [step.quantities["cost"] for step in cheap] == [
        call.cost for call in usage(entries, ports.blobs, Prices(uncached=2, output=3)).calls
    ]


def test_searches_are_counted_and_those_for_a_query_issued_before_twice() -> None:
    episode, ports = run(f"{SEARCH}<search>who is X</search>", "<search>Company  FOUNDER</search>", "Thinking.")

    assert quantities(episode, ports, "searches") == [2, 1, 0]
    assert quantities(episode, ports, "repeated_searches") == [0, 1, 0]


def test_a_query_issued_twice_in_one_step_is_repeated_once() -> None:
    episode, ports = run(f"{SEARCH}{SEARCH}")

    assert (quantities(episode, ports, "searches"), quantities(episode, ports, "repeated_searches")) == ([2], [1])


def test_a_stop_that_was_turned_down_is_counted() -> None:
    answer = '<answer cites="c1">Z</answer>'
    episode, ports = run(f"<note>Z founded it.</note>{answer}", "Thinking.", f"{answer}{answer}")

    assert quantities(episode, ports, "vetoed_stops") == [1, 0, 2]
