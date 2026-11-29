"""Trajectories: a task written out step by step, with what each step showed, wrote, earned and cost."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

import pytest
from helpers import plain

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
from limonium.accounting import usage
from limonium.contract import CanonicalValue, Criteria, OpType, blob_id, digest_of
from limonium.gates import NoDetection, WindowDetection
from limonium.render import Ledger, Rewrite
from limonium.rewards import Labels, Weights, exact_match, rewards
from limonium.trajectory import TrajectoryError, check_views, jsonl, trajectory

QUESTION = "誰が会社を創業したか？"
PART = "When was it founded?"
URL = "https://example.org/a"
PAGE = "The company was founded by X in 1999. It moved to Osaka in 2005."
SEARCH = '<search question="q1">company founder</search>'
FOUNDER = '<note question="q1">X founded the company.<support>founded by X in 1999</support></note>'
ANSWER = '<answer cites="c1">X</answer>'
EMPTY_SEARCHES = "".join(f'<search question="q2">nothing {number}</search>' for number in range(3))
WEIGHTS = Weights(outcome=1_000, progress=10, cost=-1)
LABELS = Labels(grade=exact_match("X"))


class Corpus:
    name = "corpus@1"

    def search(self, query: str) -> Sequence[Fetched]:
        return [Fetched(self.name, URL, "example.org", PAGE.encode())] if query == "company founder" else []


def run(*outputs: str) -> tuple[Episode, Ports, list[str]]:
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock())
    harness = Harness(search=Corpus(), renderer=Ledger(), exhaustion=WindowDetection())
    episode = Episode.open(TaskSpec("task-1", QUESTION, Criteria(0, 1), parts=[PART]), ports, harness)
    contexts = []

    for output in outputs:
        contexts.append(episode.context())
        episode.step(Completion(text=output, model="model@1"))

    return episode, ports, contexts


def written(episode: Episode, ports: Ports, branch: str = "") -> list[Any]:
    """The trajectory of ``episode`` as plain data, for comparing with what a test expects."""
    entries = episode.kernel.entries()
    earned = rewards(entries, ports.blobs, WEIGHTS, LABELS)

    return [plain(record) for record in trajectory(entries, ports.blobs, earned, usage(entries, ports.blobs), branch)]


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


def test_the_step_that_ends_the_task_is_marked() -> None:
    episode, ports, _ = run(SEARCH, f'{FOUNDER}<close question="q2"/>{ANSWER}')

    assert [record["done"] for record in written(episode, ports)] == [False, True]


def test_a_branch_is_told_apart_by_the_name_it_is_written_under() -> None:
    episode, ports, _ = run(SEARCH)
    fork = episode.fork()

    assert {record["branch"] for record in written(episode, ports)} == {""}
    assert {record["branch"] for record in written(fork, ports, "b1")} == {"b1"}


def test_rewards_and_usage_of_another_log_are_not_written_out() -> None:
    episode, ports, _ = run(SEARCH, FOUNDER)
    entries = episode.kernel.entries()
    earned = rewards(entries, ports.blobs)
    spent = usage(entries, ports.blobs)

    with pytest.raises(TrajectoryError, match="step 2 has no reward or no cost"):
        trajectory(entries, ports.blobs, earned[:1], spent)

    with pytest.raises(TrajectoryError, match="step 2 has no reward or no cost"):
        trajectory(entries, ports.blobs, earned, usage(entries[:6], ports.blobs))


def test_records_are_written_one_to_a_line_in_one_way() -> None:
    episode, ports, _ = run(SEARCH, FOUNDER)
    records = written(episode, ports)
    lines = jsonl(records).split(b"\n")

    assert lines[-1] == b""
    assert [json.loads(line) for line in lines[:-1]] == records
    assert QUESTION.encode() in lines[0]
    assert lines[0].startswith(b'{"branch":"","context":')


def test_the_contexts_of_a_log_come_out_the_same_when_rendered_again() -> None:
    episode, ports, _ = run(f"{SEARCH}{EMPTY_SEARCHES}", FOUNDER, "Thinking.")

    episode.context()

    check_views(episode.kernel.entries(), ports.blobs, Ledger(), WindowDetection())


def test_a_log_is_checked_with_what_its_task_was_opened_with() -> None:
    episode, ports, _ = run(SEARCH)
    entries = episode.kernel.entries()

    with pytest.raises(TrajectoryError, match="opened with the renderer ledger@0\\+greedy\\+break_even"):
        check_views(entries, ports.blobs, Ledger(rewrite=Rewrite.NEVER), WindowDetection())

    with pytest.raises(TrajectoryError, match="opened with the exhaustion window@0\\+w3, not none@0"):
        check_views(entries, ports.blobs, Ledger(), NoDetection())


def test_a_context_that_comes_out_differently_is_named() -> None:
    class Drifting(Ledger):
        """A renderer that keeps its name and changes what it shows from the second step on."""

        def render(self, view: TaskView, budget: int) -> Rendered:
            rendered = super().render(view, budget)

            return rendered if view.state.step == 0 else Rendered(rendered.text + "!", rendered.tokens, rendered.memo)

    episode, ports, _ = run(SEARCH, FOUNDER)

    with pytest.raises(TrajectoryError, match="the context of step 2 comes out differently"):
        check_views(episode.kernel.entries(), ports.blobs, Drifting(), WindowDetection())


def test_the_detector_sees_the_limits_the_task_was_opened_with() -> None:
    class Recording(WindowDetection):
        def __init__(self) -> None:
            super().__init__()
            self.asked: list[tuple[int, int]] = []

        def exhausted(self, view: TaskView, step: int, max_steps: int) -> frozenset[str]:
            self.asked.append((step, max_steps))

            return super().exhausted(view, step, max_steps)

    episode, ports, _ = run(SEARCH)
    detector = Recording()

    check_views(episode.kernel.entries(), ports.blobs, Ledger(), detector)

    assert detector.asked == [(1, 16)]
