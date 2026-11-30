"""Calls of models other than the policy: billed apart from it, each against its own earlier calls."""

from __future__ import annotations

from accounting_setup import run

from limonium import Episode, Ports
from limonium.accounting import Prices, reported_usage, usage
from limonium.calls import advice_given
from limonium.contract import CanonicalValue, OpType, canonical_bytes, digest_of

PRICES = Prices(uncached=10, output=40)


def _judge(episode: Episode, ports: Ports, model: str, prompt: bytes, params: dict[str, CanonicalValue]) -> None:
    episode.kernel.record(OpType.MODEL_CALLED, "kernel", _call("judge", ports, model, prompt, params))


def _helper(episode: Episode, ports: Ports, purpose: str, prompt: bytes, params: dict[str, CanonicalValue]) -> None:
    body = {**_call("helper", ports, "nli@1", prompt, params), "purpose": purpose}

    episode.kernel.record(OpType.MODEL_CALLED, "kernel", body)


def _call(
    role: str, ports: Ports, model: str, prompt: bytes, params: dict[str, CanonicalValue]
) -> dict[str, CanonicalValue]:
    return {
        "role": role,
        "model": model,
        "params_hash": digest_of(params),
        "input_blob": ports.blobs.put(prompt),
        "output_blob": ports.blobs.put(b"yes!"),
        "tokens_in": 30,
        "tokens_cached": 10,
        "tokens_out": 3,
        "wall_ms": 5,
    }


def test_the_calls_of_other_models_are_billed_apart_and_add_to_the_total() -> None:
    episode, ports = run(["x" * 40], ["y" * 8])
    alone = usage(episode.kernel.entries(), ports.blobs, PRICES)
    _judge(episode, ports, "nli@1", b"a" * 40, {})
    _judge(episode, ports, "nli@1", b"a" * 40 + b"b" * 8, {})
    _judge(episode, ports, "other@1", b"a" * 40, {})
    spent = usage(episode.kernel.entries(), ports.blobs, PRICES)

    assert spent.calls == alone.calls
    assert [(call.cached_tokens, call.uncached_tokens) for call in spent.helpers] == [(0, 10), (10, 2), (0, 10)]
    assert spent.total_cost == spent.cost + sum(call.cost for call in spent.helpers)


def test_the_reported_bill_takes_the_counts_of_the_other_models_as_recorded() -> None:
    episode, ports = run(["x" * 40], ["y" * 8])
    _judge(episode, ports, "nli@1", b"a", {})
    reported = reported_usage(episode.kernel.entries(), PRICES)

    assert [(call.cached_tokens, call.uncached_tokens, call.output_tokens) for call in reported.helpers] == [
        (10, 20, 3)
    ]
    assert len(reported.calls) == 1


def test_a_helper_reads_from_a_cache_of_its_own_for_each_purpose() -> None:
    episode, ports = run(["x" * 40], ["y" * 8])
    _helper(episode, ports, "advice.stop", b"a" * 40, {})
    _helper(episode, ports, "notes.state", b"a" * 40, {})
    _helper(episode, ports, "advice.stop", b"a" * 40 + b"b" * 8, {})
    _judge(episode, ports, "nli@1", b"c" * 40, {})
    episode.kernel.record(OpType.MODEL_CALLED, "kernel", _call("extractor", ports, "nli@1", b"c" * 40, {}))
    spent = usage(episode.kernel.entries(), ports.blobs, PRICES)

    assert [(call.cached_tokens, call.uncached_tokens) for call in spent.helpers] == [
        (0, 10),
        (0, 10),
        (10, 2),
        (0, 10),
        (0, 10),
    ]


def test_the_calls_whose_purpose_is_advice_are_the_advice_whoever_the_settings_name() -> None:
    episode, ports = run(["x" * 40], ["y" * 8])
    named: dict[str, CanonicalValue] = {"adviser": "sufficiency@1"}
    ports.blobs.put(canonical_bytes(named))
    _judge(episode, ports, "nli@1", b"a call of a judge", named)
    _helper(episode, ports, "notes.state", b"notes, not advice", named)
    _helper(episode, ports, "advice_board.stop", b"another purpose that begins alike", named)
    _helper(episode, ports, "advice.stop", b"is it enough?", named)
    _helper(episode, ports, "advice.rank", b"which first?", {"stored": False})
    given = advice_given(episode.kernel.entries(), ports.blobs)

    assert [(advice.kind, advice.adviser, advice.model, advice.prompt, advice.text) for advice in given] == [
        ("advice.stop", "sufficiency@1", "nli@1", "is it enough?", "yes!"),
        ("advice.rank", "", "nli@1", "which first?", "yes!"),
    ]
