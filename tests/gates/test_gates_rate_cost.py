"""Exhaustion by rate: what the searches of a question and of the task have cost."""

from __future__ import annotations

from gates_setup import OTHER_PART, PART, Task

from limonium.gates import RateDetection


def test_the_rate_pays_once_for_a_step_with_two_searches() -> None:
    task = Task()

    task.step()
    task.search(task.root)
    task.step()
    task.find(task.root)
    task.search(task.root)
    task.search(task.root)
    task.step()
    task.find(task.root)
    task.step()

    # Three searches in two steps brought 6 for 200, which is what all searches brought.
    assert task.exhausted(RateDetection()) == set()


def test_the_rate_pays_once_for_a_step_whatever_it_searched_for() -> None:
    task = Task()

    for finds in (0, 2, 1, 1):
        task.step()

        for _ in range(finds):
            task.find(task.root)

        task.search(task.root)
        task.search()

    task.step()
    task.find(task.root)

    # The last three searches for the question brought 9 for 300; the task has 15 for 400.
    assert task.exhausted(RateDetection()) == {task.root}


def test_the_rate_looks_at_each_question_by_its_own_searches() -> None:
    task = Task(PART, OTHER_PART)
    part, other = task.parts

    for step in range(4):
        task.step()

        if step > 0:
            task.find(other)

        task.search(part)
        task.search(other)

    task.step()
    task.find(other)

    assert task.exhausted(RateDetection()) == {part}


def test_the_rate_counts_what_searches_for_no_question_cost_the_task() -> None:
    task = Task()

    for finds in (0, 2, 2, 0, 0):
        task.step()

        for _ in range(finds):
            task.find(task.root)

        task.search(task.root)

    for _ in range(4):
        task.step(tokens=100)
        task.search()

    task.step()
    task.find(task.root)
    task.step()

    # The last three searches for the question brought 3 for 300. The task has 15 for 4,500 by now.
    assert task.exhausted(RateDetection()) == set()
