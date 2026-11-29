"""Exhaustion: the detector that finds nothing, and the one that looks at the last searches."""

from __future__ import annotations

from gates_setup import OTHER_PART, PART, POLICY, Task

from limonium.contract import CanonicalValue, OpType, query_id
from limonium.gates import NoDetection, WindowDetection


def test_no_detection_finds_nothing() -> None:
    task = Task()

    for _ in range(5):
        task.step()
        task.search(task.root, new=False)

    assert task.exhausted(NoDetection()) == set()
    assert NoDetection().name == "none@0"


def test_the_window_finds_a_question_whose_last_three_searches_returned_nothing_new() -> None:
    task = Task()

    for new in (True, False, False):
        task.search(task.root, new=new)

    before = task.exhausted(WindowDetection())
    task.search(task.root, new=False)

    assert before == set()
    assert task.exhausted(WindowDetection()) == {task.root}


def test_the_window_waits_for_three_searches() -> None:
    task = Task()

    task.search(task.root, new=False)
    task.search(task.root, new=False)

    assert task.exhausted(WindowDetection()) == set()
    assert task.exhausted(WindowDetection(window=2)) == {task.root}
    assert (WindowDetection().name, WindowDetection(window=2).name) == ("window@0+w3", "window@0+w2")


def test_the_window_takes_searches_in_the_order_they_were_made() -> None:
    task = Task()

    for text in ("a", "b", "c", "d"):
        task.search(task.root, new=False, text=text)

    task.search(task.root, new=True, text="a")

    assert task.exhausted(WindowDetection()) == set()


def test_the_window_leaves_out_a_search_that_has_not_returned() -> None:
    task = Task()

    for _ in range(3):
        task.search(task.root, new=False)

    waiting: dict[str, CanonicalValue] = {"query_id": query_id("corpus@1", "slow"), "text": "slow", "tool": "corpus@1"}
    task.kernel.record(OpType.QUERY_ISSUED, POLICY, {**waiting, "for_question": task.root})

    assert task.exhausted(WindowDetection()) == {task.root}


def test_the_window_looks_at_each_question_by_its_own_searches() -> None:
    task = Task(PART, OTHER_PART)
    part, other = task.parts

    for _ in range(3):
        task.search(part, new=False)
        task.search(other, new=True)
        task.search(new=False)

    assert task.exhausted(WindowDetection()) == {part}


def test_the_window_finds_only_questions_that_are_pending() -> None:
    task = Task(PART)

    for _ in range(3):
        task.search(task.parts[0], new=False)

    task.close(task.parts[0])

    assert task.exhausted(WindowDetection()) == set()
