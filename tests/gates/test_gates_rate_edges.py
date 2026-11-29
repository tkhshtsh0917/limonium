"""Exhaustion by rate: lost progress, questions that are not pending, and logs without calls."""

from __future__ import annotations

from gates_setup import OTHER_PART, PART, Task

from limonium.gates import RateDetection


def test_the_rate_finds_a_question_that_lost_what_it_had() -> None:
    task = Task()
    claims = []

    for step in range(4):
        task.step()

        if step > 0:
            claims.append(task.find(task.root))

        task.search(task.root)

    task.step()
    claims.append(task.find(task.root))

    for claim in claims[1:]:
        task.retract(claim)

    assert task.exhausted(RateDetection()) == {task.root}


def test_the_rate_finds_only_questions_that_are_pending() -> None:
    task = Task(PART)

    for _ in range(4):
        task.step()
        task.search(task.parts[0])

    task.close(task.parts[0])

    assert task.exhausted(RateDetection()) == set()


def test_the_rate_finds_only_what_brought_nothing_in_a_log_without_model_calls() -> None:
    task = Task(PART, OTHER_PART)
    part, other = task.parts

    for step in range(5):
        task.kernel.next_step()

        if step > 0:
            task.find(other)

        task.search(part)
        task.search(other)

    assert task.exhausted(RateDetection()) == {part}
