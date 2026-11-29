"""Progress: how far each question of a task has come."""

from __future__ import annotations

from gates_setup import OTHER_PART, PART, Task

from limonium.gates import question_progress


def test_a_question_has_come_as_far_as_its_own_claims() -> None:
    task = Task(PART, OTHER_PART)
    part, other = task.parts

    task.find(part)
    task.find(part)
    task.find(other)
    task.find()

    assert (question_progress(task.kernel.state, part), question_progress(task.kernel.state, other)) == (6, 3)
    assert question_progress(task.kernel.state, task.root) == 0


def test_a_question_comes_further_with_each_of_its_parts_that_is_answered() -> None:
    task = Task(PART, OTHER_PART)
    part, other = task.parts

    task.close(part, task.find(part))
    task.close(other)

    assert question_progress(task.kernel.state, task.root) == 4
    assert question_progress(task.kernel.state, part) == 1 + 2
