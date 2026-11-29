"""Rewards: which steps earn one, and how an answer is graded."""

from __future__ import annotations

from rewards_setup import ANSWER, FOUNDER, SEARCH, earned, quantities, run

from limonium.rewards import Labels, Weights, exact_match, rewards


def test_every_step_the_model_was_called_in_earns_a_reward() -> None:
    episode, ports = run(SEARCH, FOUNDER, "Thinking.")

    assert [step.step for step in earned(episode, ports)] == [1, 2, 3]


def test_a_step_that_was_only_rendered_earns_nothing_yet() -> None:
    episode, ports = run(SEARCH)

    episode.context()

    assert [step.step for step in earned(episode, ports)] == [1]


def test_unless_told_otherwise_only_the_grade_of_the_answer_counts() -> None:
    episode, ports = run(SEARCH, f"{FOUNDER}{ANSWER}")
    graded = rewards(episode.kernel.entries(), ports.blobs, labels=Labels(grade=exact_match("X")))

    assert Weights() == Weights(
        outcome=1, evidence=0, progress=0, cost=0, searches=0, repeated_searches=0, vetoed_stops=0
    )
    assert [step.reward for step in graded] == [0, 1]
    assert graded[1].terms == {
        "outcome": 1,
        "evidence": 0,
        "progress": 0,
        "cost": 0,
        "searches": 0,
        "repeated_searches": 0,
        "vetoed_stops": 0,
    }


def test_an_answer_is_graded_in_the_step_that_commits_it() -> None:
    episode, ports = run(SEARCH, FOUNDER, ANSWER)

    assert quantities(episode, ports, "outcome", Labels(grade=exact_match("X"))) == [0, 0, 1]
    assert quantities(episode, ports, "outcome", Labels(grade=exact_match("Y"))) == [0, 0, 0]
    assert quantities(episode, ports, "outcome", Labels(grade=len)) == [0, 0, 1]


def test_an_answer_that_was_turned_down_is_not_graded() -> None:
    episode, ports = run('<note>Z founded it.</note><answer cites="c1">X</answer>')

    assert quantities(episode, ports, "outcome", Labels(grade=exact_match("X"))) == [0]


def test_without_a_grader_an_answer_earns_nothing() -> None:
    episode, ports = run(SEARCH, f"{FOUNDER}{ANSWER}")

    assert quantities(episode, ports, "outcome") == [0, 0]


def test_exact_match_compares_answers_once_they_are_normalized() -> None:
    grade = exact_match("X Corporation", "X Corp.")

    assert (grade("ｘ  CORPORATION"), grade("x corp."), grade("X")) == (1, 1, 0)
