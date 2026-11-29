"""Exhaustion by rate: a question's last searches against what searching brings the task."""

from __future__ import annotations

from gates_setup import Task

from limonium.accounting import Prices
from limonium.gates import RateDetection


def test_the_rate_names_what_it_was_set_up_with() -> None:
    assert RateDetection().name == "rate@0+w3+late2+rho10+out40+bytes4@1"
    assert RateDetection(prices=Prices(5, 20), window=4, late_factor=3).name == "rate@0+w4+late3+rho5+out20+bytes4@1"


def test_the_rate_finds_a_question_whose_last_three_searches_brought_nothing() -> None:
    task = Task()

    for _ in range(3):
        task.step()
        task.search(task.root)

    unread = task.exhausted(RateDetection())
    task.step()

    assert unread == set()
    assert task.exhausted(RateDetection()) == {task.root}


def test_the_rate_does_not_find_a_question_that_comes_forward_as_fast_as_the_task() -> None:
    task = steady_task(steps=5)

    assert task.exhausted(RateDetection(), max_steps=100) == set()


def test_the_rate_raises_the_bar_once_half_of_the_steps_are_taken() -> None:
    task = steady_task(steps=5)

    assert task.exhausted(RateDetection(), max_steps=10) == set()
    assert task.exhausted(RateDetection(), max_steps=9) == {task.root}
    assert task.exhausted(RateDetection(late_factor=1), max_steps=9) == set()


def steady_task(steps: int) -> Task:
    """A task in which every search brings one claim with its quote, noted in the step after."""
    task = Task()

    for step in range(steps):
        task.step()

        if step > 0:
            task.find(task.root)

        task.search(task.root)

    return task


def test_the_rate_finds_a_question_whose_searches_bring_less_than_they_did() -> None:
    task = slowing_task()

    # The last three searches that were read brought 3 for 300; all six brought 15 for 600.
    assert task.exhausted(RateDetection()) == {task.root}


def test_the_rate_holds_cheap_searches_to_less() -> None:
    task = slowing_task(early_tokens=20, late_tokens=1)

    # The last three brought 3 for 30; all six brought 15 for 630.
    assert task.exhausted(RateDetection()) == set()


def slowing_task(early_tokens: int = 10, late_tokens: int = 10) -> Task:
    """A task whose first searches bring two claims each, and whose later ones one claim between them."""
    task = Task()

    for finds, tokens in ((0, early_tokens), (2, early_tokens), (2, early_tokens), (0, late_tokens), (0, late_tokens)):
        task.step(tokens)

        for _ in range(finds):
            task.find(task.root)

        task.search(task.root)

    task.step(late_tokens)
    task.find(task.root)
    task.search(task.root)
    task.step()

    return task
