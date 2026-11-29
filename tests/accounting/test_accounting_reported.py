"""Accounting: the bill with the tokens as the side that ran the model reported them."""

from __future__ import annotations

import pytest
from accounting_setup import run

from limonium import Kernel, Ports
from limonium.accounting import Prices, reported_usage, usage
from limonium.contract import CanonicalValue, OpType, digest_of


def opened() -> tuple[Kernel, Ports]:
    episode, ports = run([], [])

    return episode.kernel, ports


def record_call(kernel: Kernel, ports: Ports, *, taken: int, cached: int, produced: int, role: str = "policy") -> None:
    body: dict[str, CanonicalValue] = {
        "role": role,
        "model": "model@1",
        "params_hash": digest_of({}),
        "input_blob": ports.blobs.put(b"a context"),
        "output_blob": ports.blobs.put(b"an output"),
        "tokens_in": taken,
        "tokens_cached": cached,
        "tokens_out": produced,
        "wall_ms": 0,
    }

    kernel.next_step()
    kernel.record(OpType.MODEL_CALLED, "kernel", body)


def test_the_reported_bill_takes_the_tokens_of_each_call_as_they_were_reported() -> None:
    kernel, ports = opened()

    record_call(kernel, ports, taken=100, cached=60, produced=5)
    record_call(kernel, ports, taken=130, cached=0, produced=7)
    calls = reported_usage(kernel.entries(), Prices(uncached=10, output=40)).calls

    assert [(call.step, call.cached_tokens, call.uncached_tokens, call.output_tokens) for call in calls] == [
        (1, 60, 40, 5),
        (2, 0, 130, 7),
    ]
    assert [call.cost for call in calls] == [60 + 40 * 10 + 5 * 40, 130 * 10 + 7 * 40]


def test_the_reported_bill_follows_the_prices_it_is_computed_with() -> None:
    kernel, ports = opened()

    record_call(kernel, ports, taken=100, cached=60, produced=5)

    assert reported_usage(kernel.entries(), Prices(uncached=3, output=2)).cost == 60 + 40 * 3 + 5 * 2


def test_an_input_read_from_the_cache_in_full_is_charged_as_such() -> None:
    kernel, ports = opened()

    record_call(kernel, ports, taken=100, cached=100, produced=0)
    call = reported_usage(kernel.entries()).calls[0]

    assert (call.cached_tokens, call.uncached_tokens, call.cost) == (100, 0, 100)


def test_a_report_of_more_cached_tokens_than_input_is_an_error() -> None:
    kernel, ports = opened()

    record_call(kernel, ports, taken=100, cached=101, produced=5)

    with pytest.raises(ValueError, match="step 1 reports 101 tokens read from the cache out of 100"):
        reported_usage(kernel.entries())


def test_the_reported_bill_charges_the_calls_of_the_policy_only() -> None:
    kernel, ports = opened()

    record_call(kernel, ports, taken=9, cached=0, produced=1, role="judge")
    record_call(kernel, ports, taken=100, cached=60, produced=5)
    bill = reported_usage(kernel.entries())

    assert [call.step for call in bill.calls] == [2]
    assert (bill.reported_tokens_in, bill.reported_tokens_out) == (109, 6)


def test_the_two_bills_part_where_the_cache_did_not_keep_what_the_contexts_share() -> None:
    episode, ports = run(["x" * 40, "x" * 40 + "z" * 20], ["<search>company founder</search>", "y" * 4])
    entries = episode.kernel.entries()
    counted, reported = usage(entries, ports.blobs), reported_usage(entries)

    assert [(call.cached_tokens, call.uncached_tokens) for call in counted.calls] == [(0, 10), (10, 5)]
    assert [(call.cached_tokens, call.uncached_tokens) for call in reported.calls] == [(0, 500), (0, 500)]
    assert (reported.searches, reported.fetches, reported.wall_ms) == (
        counted.searches,
        counted.fetches,
        counted.wall_ms,
    )
