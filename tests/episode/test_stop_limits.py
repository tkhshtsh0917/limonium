"""Stopping: how long an answer is held back."""

from __future__ import annotations

from stop_setup import ANSWER, FOUNDER, PART, SEARCH, open_episode, take, vetoes


def test_after_two_vetoes_what_is_pending_holds_an_answer_back_no_longer() -> None:
    episode, _ = open_episode(PART)

    take(episode, SEARCH, f"{FOUNDER}{ANSWER}", ANSWER, ANSWER)

    assert vetoes(episode) == [["required_open"], ["required_open"]]
    assert episode.done


def test_how_often_an_answer_is_held_back_is_up_to_the_harness() -> None:
    episode, _ = open_episode(PART, max_vetoes=0)

    take(episode, SEARCH, f"{FOUNDER}{ANSWER}")

    assert vetoes(episode) == []


def test_a_claim_that_cannot_be_cited_is_turned_down_however_often() -> None:
    episode, _ = open_episode()
    answer = '<answer cites="c1">Z</answer>'

    take(episode, f"<note>Z founded the company.</note>{answer}", answer, answer)

    assert vetoes(episode) == [["cited_not_citable"]] * 3
    assert not episode.done


def test_the_last_step_lets_an_answer_through_whatever_is_pending() -> None:
    episode, _ = open_episode(PART, max_steps=2)

    take(episode, SEARCH, f"{FOUNDER}{ANSWER}")

    assert vetoes(episode) == []
    assert episode.kernel.state.answer is not None
