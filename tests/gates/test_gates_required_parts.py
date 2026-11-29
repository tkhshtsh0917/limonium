"""Objections: the parts of a task that hold an answer back."""

from __future__ import annotations

from gates_setup import OTHER_PART, PART, Task

from limonium.gates import REQUIRED_OPEN, objections


def test_nothing_holds_an_answer_back_in_a_task_without_parts() -> None:
    task = Task()

    assert objections(task.kernel.state, [task.find(task.root)], []) == []


def test_a_part_of_the_task_that_is_open_holds_an_answer_back() -> None:
    task = Task(PART)

    assert objections(task.kernel.state, [], []) == [REQUIRED_OPEN]


def test_a_part_that_is_answered_or_given_up_holds_nothing_back() -> None:
    task = Task(PART, OTHER_PART)
    part, other = task.parts

    task.close(part, task.find(part))
    task.close(other)

    assert objections(task.kernel.state, [], []) == []


def test_a_part_whose_claim_no_longer_holds_holds_an_answer_back_again() -> None:
    task = Task(PART)
    claim = task.find(task.parts[0])

    task.close(task.parts[0], claim)
    task.retract(claim)

    assert objections(task.kernel.state, [], []) == [REQUIRED_OPEN]


def test_a_part_whose_search_has_run_dry_holds_nothing_back() -> None:
    task = Task(PART, OTHER_PART)

    assert objections(task.kernel.state, [], task.parts) == []
    assert objections(task.kernel.state, [], task.parts[:1]) == [REQUIRED_OPEN]


def test_a_question_opened_while_the_task_runs_holds_nothing_back() -> None:
    task = Task()

    task.step()
    task.question(PART, parent=task.root)

    assert objections(task.kernel.state, [], []) == []
