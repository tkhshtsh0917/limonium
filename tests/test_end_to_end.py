"""From a question to a trajectory: tasks over a small fixed corpus, carried to their end by scripted policies."""

from __future__ import annotations

import json

import pytest
from end_to_end_cases import CASES, Case
from world import drive, open_task, scripted

from limonium import Episode, Ports
from limonium.accounting import usage
from limonium.contract import OpType, state_hash
from limonium.gates import WindowDetection, progress
from limonium.render import AppendOnly, Ledger
from limonium.replay import replay
from limonium.rewards import Labels, Weights, exact_match, rewards
from limonium.trajectory import check_views, jsonl, trajectory

WEIGHTS = Weights(
    outcome=1_000, evidence=100, progress=10, cost=0, searches=-5, repeated_searches=-50, vetoed_stops=-200
)


def carried_out(case: Case, renderer: Ledger | AppendOnly) -> tuple[Episode, Ports]:
    episode, ports = open_task(case.question, *case.parts, renderer=renderer, max_steps=len(case.outputs))

    drive(episode, scripted(case.outputs))

    return episode, ports


@pytest.mark.parametrize("case", CASES, ids=[case.question for case in CASES])
@pytest.mark.parametrize("renderer", [Ledger(), AppendOnly()], ids=["ledger", "append_only"])
def test_a_task_runs_to_its_end_and_leaves_a_record_that_can_be_scored_written_out_and_replayed(
    case: Case, renderer: Ledger | AppendOnly
) -> None:
    episode, ports = carried_out(case, renderer)
    entries, state = episode.kernel.entries(), episode.kernel.state
    labels = Labels(grade=exact_match(case.answer) if case.answer else None, evidence=case.evidence)
    earned = rewards(entries, ports.blobs, WEIGHTS, labels)
    records = trajectory(entries, ports.blobs, earned, usage(entries, ports.blobs))

    assert episode.done
    assert (state.answer is not None) == (case.answer is not None)
    assert sum(entry.op.type is OpType.STOP_VETOED for entry in entries) == case.vetoes
    assert sum(step.reward for step in earned) == case.total
    assert sum(step.quantities["progress"] for step in earned) == progress(state)
    assert [record["step"] for record in records] == list(range(1, len(case.outputs) + 1))
    assert [json.loads(line)["output"] for line in jsonl(records).splitlines()] == list(case.outputs)
    assert records[-1]["done"]

    check_views(entries, ports.blobs, renderer, WindowDetection())

    assert state_hash(replay(entries, ports.blobs, renderer, WindowDetection()).kernel.state) == state_hash(state)


def test_the_answer_that_was_committed_is_the_one_the_policy_gave() -> None:
    episode, ports = carried_out(CASES[1], Ledger())
    answer = episode.kernel.state.answer

    assert answer is not None
    assert ports.blobs.get(answer.answer_blob) == b"Nagoya"
    assert len(answer.cited) == 2


def test_a_policy_can_be_any_function_from_a_context_to_what_a_model_wrote() -> None:
    episode, _ = open_task(CASES[0].question, max_steps=4)
    seen: list[str] = []

    def reading(context: str) -> str:
        """Search first, then answer with the name that stands before the words "in 1999" in what is shown."""
        seen.append(context)

        if "founded by" not in context:
            return '<search question="q1">Acme Robotics founded</search>'

        name = context.split("founded by ")[1].split(" in 1999")[0]

        return (
            f'<note question="q1" as="n">{name} founded it.<support>founded by {name} in 1999</support></note>'
            f'<answer cites="n">{name}</answer>'
        )

    drive(episode, lambda context: scripted([reading(context)])(context))

    assert len(seen) == 2
    assert episode.kernel.state.answer is not None
    assert episode.kernel.blobs.get(episode.kernel.state.answer.answer_blob) == b"Hana Mori"
