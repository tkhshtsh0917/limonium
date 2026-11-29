"""Accounting: the bill follows from the log, and a context is charged by what it shares with the last."""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from limonium import (
    Completion,
    Episode,
    Fetched,
    Harness,
    ManualClock,
    MemoryBlobStore,
    MemoryLog,
    Ports,
    Rendered,
    TaskSpec,
    TaskView,
)
from limonium.accounting import ByteEstimate, CallCost, Prices, usage
from limonium.contract import CanonicalValue, Criteria, OpType, digest_of

PAGE = "The company was founded by X in 1999."


class Script:
    """A renderer that returns the next of the contexts it was given."""

    name = "script@test"

    def __init__(self, *contexts: str) -> None:
        self._contexts = list(contexts)

    def render(self, view: TaskView, budget: int) -> Rendered:
        return Rendered(self._contexts.pop(0), 0)


class Corpus:
    name = "corpus@1"

    def __init__(self, clock: ManualClock) -> None:
        self._clock = clock

    def search(self, query: str) -> Sequence[Fetched]:
        self._clock.advance(7)

        return [Fetched(self.name, "https://example.org/a", "example.org", PAGE.encode(), wall_ms=3)]


def run(contexts: list[str], outputs: list[str]) -> tuple[Episode, Ports]:
    clock = ManualClock()
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=clock)
    spec = TaskSpec(task="task-1", question_text="Who founded the company?", criteria=Criteria(0, 1))
    episode = Episode.open(spec, ports, Harness(search=Corpus(clock), renderer=Script(*contexts)))

    for output in outputs:
        episode.context()
        episode.step(Completion(text=output, model="model@1", tokens_in=500, tokens_out=50, wall_ms=1_000))

    return episode, ports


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


def test_the_cost_of_a_task_is_the_cost_of_its_calls() -> None:
    episode, ports = run(["x" * 40, "x" * 40 + "z" * 20], ["y" * 8, "y" * 4])
    bill = usage(episode.kernel.entries(), ports.blobs, Prices(uncached=10, output=40))

    assert bill.cost == (100 + 80) + (10 + 50 + 40)


def test_dearer_new_input_makes_a_rewritten_context_dearer() -> None:
    episode, ports = run(["x" * 40, "w" * 40], ["a", "b"])
    entries = episode.kernel.entries()

    assert (
        usage(entries, ports.blobs, Prices(uncached=10)).cost - usage(entries, ports.blobs, Prices(uncached=5)).cost
        == 2 * 10 * 5
    )


def test_the_bill_counts_what_the_task_did() -> None:
    episode, ports = run(
        ["a", "b"], ["<search>company founder</search><open>https://example.org/a</open>", "<search>founder"]
    )
    bill = usage(episode.kernel.entries(), ports.blobs)

    assert (bill.searches, bill.fetches, bill.rejections) == (1, 1, 2)
    assert (bill.reported_tokens_in, bill.reported_tokens_out) == (1_000, 100)
    assert bill.wall_ms == 1_000 + 1_000 + 7 + 3


def test_the_bill_of_a_prefix_is_the_bill_so_far() -> None:
    episode, ports = run(["x" * 40, "x" * 40 + "z" * 20], ["y" * 8, "y" * 4])
    entries = episode.kernel.entries()
    first_call = next(index for index, entry in enumerate(entries) if entry.op.type is OpType.MODEL_CALLED)

    assert usage(entries[: first_call + 1], ports.blobs).calls == usage(entries, ports.blobs).calls[:1]
