"""Replay: the calls a driver recorded beside the policy are recorded again where they stood."""

from __future__ import annotations

from notes_setup import Counting
from replay_setup import OUTPUTS, QUESTION, ops
from world import KeywordSearch, Library, open_task

from limonium import Completion, Episode, ManualClock, MemoryBlobStore, MemoryLog, Ports, TaskSpec
from limonium.contract import Criteria
from limonium.episode import Harness
from limonium.gates import WindowDetection
from limonium.ports import Advice
from limonium.render import BeliefFreeform, Ledger
from limonium.replay import replay


def _said(text: str) -> Advice:
    return Advice(f"About {text}?", Completion(text, "scorer-model@1", tokens_in=9, tokens_out=2, params={"n": 3}))


def _driven(episode: Episode, outputs: list[str]) -> None:
    """Carry out ``outputs``, recording a call in every place a driver can record one in."""
    for number, output in enumerate(outputs):
        episode.record_helper("score.queries", _said(f"before {number}"), "scorer@1")
        episode.context()
        episode.record_helper("score.queries", _said(f"shown {number}"), "scorer@1")
        episode.record_helper("check.answer", _said(f"checked {number}"), "checker@2")
        episode.step(Completion(text=output, model="script@1"))


def test_a_task_carried_to_its_end_is_replayed_op_for_op() -> None:
    episode, ports = open_task(QUESTION)

    _driven(episode, OUTPUTS)
    again = replay(episode.kernel.entries(), ports.blobs, Ledger(), WindowDetection())

    assert episode.done
    assert ops(again.kernel.entries()) == ops(episode.kernel.entries())


def test_a_task_in_progress_is_replayed_with_the_calls_made_after_its_last_step() -> None:
    episode, ports = open_task(QUESTION)

    _driven(episode, OUTPUTS[:2])
    episode.record_helper("score.queries", _said("after the step"), "scorer@1")
    stepped = replay(episode.kernel.entries(), ports.blobs, Ledger(), WindowDetection())
    episode.context()
    episode.record_helper("score.queries", _said("while shown"), "scorer@1")
    shown = replay(episode.kernel.entries(), ports.blobs, Ledger(), WindowDetection())

    assert ops(shown.kernel.entries()) == ops(episode.kernel.entries())
    assert ops(stepped.kernel.entries()) == ops(episode.kernel.entries())[:-2]


def test_a_task_with_calls_before_its_first_context_only_is_replayed_op_for_op() -> None:
    episode, ports = open_task(QUESTION)

    episode.record_helper("score.queries", _said("the question"), "scorer@1")
    again = replay(episode.kernel.entries(), ports.blobs, Ledger(), WindowDetection())

    assert ops(again.kernel.entries()) == ops(episode.kernel.entries())


def test_the_calls_of_a_driver_stand_after_the_notes_of_the_harness_as_they_did() -> None:
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock())
    harness = Harness(
        KeywordSearch(), BeliefFreeform(), Library(), 4, exhaustion=WindowDetection(), state_writer=Counting()
    )
    episode = Episode.open(TaskSpec("task:notes", QUESTION, Criteria(0, 1)), ports, harness)

    _driven(episode, OUTPUTS)
    again = replay(episode.kernel.entries(), ports.blobs, BeliefFreeform(), WindowDetection())

    assert ops(again.kernel.entries()) == ops(episode.kernel.entries())
