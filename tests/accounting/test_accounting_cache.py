"""Accounting: what of a context is read from the cache, and what is new input."""

from __future__ import annotations

import pytest
from accounting_setup import run

from limonium.accounting import ByteEstimate, CallCost, Prices, usage
from limonium.contract import CanonicalValue, OpType, digest_of


@pytest.mark.parametrize(("text", "tokens"), [("", 0), ("a", 1), ("abcd", 1), ("abcde", 2), ("設立", 2), ("\ud800", 1)])
def test_the_byte_estimate_counts_a_token_for_every_four_bytes(text: str, tokens: int) -> None:
    assert ByteEstimate().count(text) == tokens


def test_the_first_context_is_new_input_in_full() -> None:
    episode, ports = run(["x" * 40], ["y" * 8])

    (call,) = usage(episode.kernel.entries(), ports.blobs, Prices(uncached=10, output=40)).calls

    assert call == CallCost(step=1, cached_tokens=0, uncached_tokens=10, output_tokens=2, cost=10 * 10 + 2 * 40)


def test_a_context_that_grows_by_appending_reads_what_was_there_from_the_cache() -> None:
    episode, ports = run(["x" * 40, "x" * 40 + "z" * 20], ["y" * 8, "y" * 4])

    second = usage(episode.kernel.entries(), ports.blobs, Prices(uncached=10, output=40)).calls[1]

    assert second == CallCost(step=2, cached_tokens=10, uncached_tokens=5, output_tokens=1, cost=10 + 5 * 10 + 1 * 40)


def test_a_context_that_changes_at_its_start_is_new_input_in_full() -> None:
    episode, ports = run(["x" * 40, "w" + "x" * 39], ["y" * 8, "y" * 8])

    second = usage(episode.kernel.entries(), ports.blobs).calls[1]

    assert (second.cached_tokens, second.uncached_tokens) == (0, 10)


def test_a_context_is_compared_with_the_one_before_it_only() -> None:
    episode, ports = run(["x" * 40, "w" * 40, "x" * 40], ["a", "b", "c"])

    third = usage(episode.kernel.entries(), ports.blobs).calls[2]

    assert third.cached_tokens == 0


def test_a_call_of_another_model_does_not_come_between_two_contexts() -> None:
    episode, ports = run(["x" * 40], ["y" * 8])
    kernel = episode.kernel
    judged: dict[str, CanonicalValue] = {
        "role": "judge",
        "model": "nli@1",
        "params_hash": digest_of({}),
        "input_blob": ports.blobs.put(b"Does the passage entail the claim?"),
        "output_blob": ports.blobs.put(b"entails"),
        "tokens_in": 9,
        "tokens_cached": 0,
        "tokens_out": 1,
        "wall_ms": 20,
    }

    kernel.record(OpType.MODEL_CALLED, "kernel", judged)
    kernel.next_step()
    kernel.record(OpType.MODEL_CALLED, "kernel", {**judged, "role": "policy", "input_blob": ports.blobs.put(b"x" * 60)})
    calls = usage(kernel.entries(), ports.blobs).calls

    assert [call.step for call in calls] == [1, 2]
    assert calls[1].cached_tokens == 10
