"""Progress: how far a task has come."""

from __future__ import annotations

from gates_setup import PART, Task

from limonium.contract import CanonicalValue, OpType, Polarity
from limonium.gates import progress


def test_a_task_that_has_found_nothing_has_come_nowhere() -> None:
    assert progress(Task().kernel.state) == 0


def test_a_quote_and_the_claim_it_makes_citable_count_as_progress() -> None:
    task = Task()

    task.find()

    assert progress(task.kernel.state) == 1 + 2


def test_a_quote_counts_even_when_its_claim_cannot_be_cited_yet() -> None:
    task = Task(min_sources=2)

    task.find()

    assert progress(task.kernel.state) == 1


def test_a_quote_against_a_claim_counts_as_progress_too() -> None:
    task = Task()

    task.find(polarity=Polarity.REFUTE)

    assert progress(task.kernel.state) == 1


def test_a_quote_that_a_judge_found_to_say_nothing_does_not_count() -> None:
    task = Task()
    claim = task.find()
    verdict: dict[str, CanonicalValue] = {
        "claim_id": claim,
        "span_id": task.kernel.state.claims[claim].links[0].span_id,
        "verdict": "neutral",
        "score": 5_000,
        "tier": 1,
    }

    task.kernel.record(OpType.LINK_JUDGED, "judge:nli@1", verdict)

    assert progress(task.kernel.state) == 0


def test_an_answered_question_counts_as_progress() -> None:
    task = Task(PART)

    task.close(task.parts[0], task.find(task.parts[0]))

    assert progress(task.kernel.state) == 1 + 2 + 4


def test_a_question_given_up_does_not_count_as_progress() -> None:
    task = Task(PART)

    task.close(task.parts[0])

    assert progress(task.kernel.state) == 0


def test_a_withdrawn_claim_takes_its_progress_back() -> None:
    task = Task()

    task.retract(task.find())

    assert progress(task.kernel.state) == 0
