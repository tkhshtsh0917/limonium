"""Trajectories: what a record holds."""

from __future__ import annotations

from trajectory_setup import FOUNDER, LABELS, SEARCH, WEIGHTS, run, written

from limonium.accounting import usage
from limonium.contract import CanonicalValue, OpType, blob_id, digest_of
from limonium.rewards import rewards


def test_a_trajectory_has_a_record_for_every_step_the_model_was_called_in() -> None:
    episode, ports, _ = run(SEARCH, FOUNDER)

    episode.context()

    assert [record["step"] for record in written(episode, ports)] == [1, 2]


def test_a_call_of_another_model_is_not_a_step_of_the_trajectory() -> None:
    episode, ports, _ = run(SEARCH)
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

    episode.kernel.record(OpType.MODEL_CALLED, "kernel", judged)

    assert [record["model"] for record in written(episode, ports)] == ["model@1"]


def test_a_record_holds_what_the_model_saw_and_what_it_wrote() -> None:
    episode, ports, contexts = run(SEARCH, f"書き留める。{FOUNDER}")
    second = written(episode, ports)[1]

    assert (second["context"], second["output"]) == (contexts[1], f"書き留める。{FOUNDER}")
    assert second["context_hash"] == blob_id(contexts[1].encode())
    assert (second["task"], second["model"]) == ("task-1", "model@1")


def test_a_record_holds_what_the_step_earned_term_by_term() -> None:
    episode, ports, _ = run(SEARCH, FOUNDER)
    entries = episode.kernel.entries()
    earned = rewards(entries, ports.blobs, WEIGHTS, LABELS)
    records = written(episode, ports)

    assert [record["reward"] for record in records] == [step.reward for step in earned]
    assert [record["terms"] for record in records] == [dict(step.terms) for step in earned]
    assert [record["quantities"] for record in records] == [dict(step.quantities) for step in earned]
    assert records[1]["quantities"]["progress"] == 3


def test_a_record_holds_what_the_step_cost() -> None:
    episode, ports, _ = run(SEARCH, FOUNDER)
    calls = usage(episode.kernel.entries(), ports.blobs).calls
    records = written(episode, ports)

    assert [record["cost"] for record in records] == [call.cost for call in calls]
    assert [record["tokens"] for record in records] == [
        {"cached": call.cached_tokens, "uncached": call.uncached_tokens, "output": call.output_tokens} for call in calls
    ]
