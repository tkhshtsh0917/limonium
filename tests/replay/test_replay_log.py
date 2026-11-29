"""Replay: a recorded task is carried out again and arrives where it did."""

from __future__ import annotations

from replay_setup import ANSWER, FOUNDER, OUTPUTS, QUESTION, SEARCH, ops
from world import ACME, drive, open_task, scripted

from limonium import Completion
from limonium.contract import OpType, state_hash
from limonium.gates import WindowDetection
from limonium.render import AppendOnly, Ledger
from limonium.replay import replay


def test_a_replay_writes_the_log_again_op_for_op() -> None:
    episode, ports = open_task(QUESTION)

    drive(episode, scripted(OUTPUTS))
    again = replay(episode.kernel.entries(), ports.blobs, Ledger(), WindowDetection())

    assert ops(again.kernel.entries()) == ops(episode.kernel.entries())
    assert state_hash(again.kernel.state) == state_hash(episode.kernel.state)
    assert again.done


def test_a_replay_needs_neither_the_model_nor_the_tools() -> None:
    episode, ports = open_task(QUESTION)

    drive(episode, scripted(OUTPUTS))
    again = replay(episode.kernel.entries(), ports.blobs, Ledger(), WindowDetection())
    rejected = [
        entry.op.body["reason_code"] for entry in again.kernel.entries() if entry.op.type is OpType.PROPOSAL_REJECTED
    ]

    assert rejected == ["source_not_found"]
    assert again.kernel.state.answer is not None


def test_a_task_in_progress_is_replayed_up_to_where_it_stands() -> None:
    episode, ports = open_task(QUESTION)

    for output in OUTPUTS[:2]:
        episode.context()
        episode.step(Completion(text=output, model="script@1"))

    stepped = replay(episode.kernel.entries(), ports.blobs, Ledger(), WindowDetection())
    episode.context()
    shown = replay(episode.kernel.entries(), ports.blobs, Ledger(), WindowDetection())

    assert [len(again.kernel.entries()) for again in (stepped, shown)] == [
        len(episode.kernel.entries()) - 1,
        len(episode.kernel.entries()),
    ]
    assert not shown.done


def test_a_branch_is_replayed_from_its_own_log() -> None:
    episode, ports = open_task(QUESTION)

    for output in OUTPUTS[:2]:
        episode.context()
        episode.step(Completion(text=output, model="script@1"))

    fork = episode.fork()
    drive(fork, scripted([ANSWER]))
    drive(episode, scripted(["Thinking.", ANSWER]))

    assert ops(replay(fork.kernel.entries(), ports.blobs, Ledger(), WindowDetection()).kernel.entries()) == ops(
        fork.kernel.entries()
    )
    assert len(fork.kernel.entries()) != len(episode.kernel.entries())


def test_a_task_that_had_no_tool_to_fetch_with_is_replayed_without_one() -> None:
    episode, ports = open_task(QUESTION, with_library=False)

    drive(episode, scripted([f"{SEARCH}<open>{ACME}</open>", f"{FOUNDER}{ANSWER}"]))
    again = replay(episode.kernel.entries(), ports.blobs, Ledger(), WindowDetection())

    assert ops(again.kernel.entries()) == ops(episode.kernel.entries())


def test_a_task_with_parts_and_another_renderer_is_replayed_the_same_way() -> None:
    episode, ports = open_task("Where was the founder born?", QUESTION, renderer=AppendOnly(), max_steps=3)

    drive(episode, scripted([SEARCH, "Thinking.", "Thinking."]))
    again = replay(episode.kernel.entries(), ports.blobs, AppendOnly(), WindowDetection())

    assert ops(again.kernel.entries()) == ops(episode.kernel.entries())
    assert again.done
    assert again.kernel.state.answer is None
