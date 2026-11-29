"""Objections: the contested claims that hold an answer back."""

from __future__ import annotations

from gates_setup import PART, Task

from limonium.contract import Polarity
from limonium.gates import CONFLICT_BLOCKING, REQUIRED_OPEN, objections


def test_a_contested_claim_on_a_question_the_answer_rests_on_holds_it_back() -> None:
    task = Task()
    cited = task.find(task.root)
    disputed = task.find(task.root)

    task.kernel.anchor(disputed, "Page 2 says that fact", Polarity.REFUTE)

    assert objections(task.kernel.state, [cited], []) == [CONFLICT_BLOCKING]


def test_a_contested_claim_elsewhere_holds_nothing_back() -> None:
    task = Task()

    task.step()
    part = task.question(PART, parent=task.root)
    cited = task.find(task.root)
    disputed = task.find(part)
    loose = task.find()

    task.kernel.anchor(disputed, "Page 2 says that fact", Polarity.REFUTE)
    task.kernel.anchor(loose, "Page 3 says that fact", Polarity.REFUTE)

    assert objections(task.kernel.state, [cited, task.find()], []) == []
    assert objections(task.kernel.state, [], []) == []


def test_a_conflict_on_a_question_whose_search_has_run_dry_holds_nothing_back() -> None:
    task = Task()
    cited = task.find(task.root)

    task.kernel.anchor(task.find(task.root), "Page 2 says that fact", Polarity.REFUTE)

    assert objections(task.kernel.state, [cited], [task.root]) == []


def test_everything_that_holds_an_answer_back_is_named() -> None:
    task = Task(PART)
    cited = task.find(task.root)

    task.kernel.anchor(task.find(task.root), "Page 2 says that fact", Polarity.REFUTE)

    assert objections(task.kernel.state, [cited], []) == [REQUIRED_OPEN, CONFLICT_BLOCKING]
