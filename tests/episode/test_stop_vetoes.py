"""Stopping: what holds an answer back, and how the model is told."""

from __future__ import annotations

from stop_setup import ANSWER, FOUNDER, PART, SEARCH, open_episode, take, vetoes


def test_an_answer_waits_while_a_part_of_the_task_is_open() -> None:
    episode, _ = open_episode(PART)

    take(episode, SEARCH, f"{FOUNDER}{ANSWER}")

    assert vetoes(episode) == [["required_open"]]
    assert not episode.done


def test_the_model_is_told_what_holds_its_answer_back() -> None:
    episode, _ = open_episode(PART)

    take(episode, SEARCH, f"{FOUNDER}{ANSWER}")

    assert episode.context().endswith(
        "The answer was not accepted: a question the task asks is still open (close it with claims, or give it up).\n"
    )


def test_an_answer_goes_through_once_the_part_is_given_up() -> None:
    episode, _ = open_episode(PART)

    take(episode, SEARCH, f'{FOUNDER}<close question="q2"/>{ANSWER}')

    assert vetoes(episode) == []
    assert episode.done


def test_an_answer_goes_through_once_the_part_is_answered() -> None:
    episode, _ = open_episode(PART)
    year = '<note question="q2" as="n">It was founded in 1999.<support>founded by X in 1999</support></note>'

    take(episode, SEARCH, f'{FOUNDER}{year}<close question="q2" claims="n"/>{ANSWER}')

    assert vetoes(episode) == []
    assert episode.kernel.state.answer is not None


def test_a_contested_claim_on_the_question_holds_an_answer_back() -> None:
    episode, _ = open_episode()
    rival = (
        '<note question="q1">Y founded the company.<support>founded by Y in 2001</support>'
        "<refute>founded by X in 1999</refute></note>"
    )

    take(episode, f"{SEARCH}<search>founder dispute</search>", f"{FOUNDER}{rival}{ANSWER}")

    assert vetoes(episode) == [["conflict_blocking"]]


def test_everything_that_holds_an_answer_back_is_named_in_order() -> None:
    episode, _ = open_episode(PART)
    unsupported = '<note question="q1" as="n">Z founded the company.</note>'
    disputed = '<note claim="c2"><refute>It moved to Osaka in 2005</refute></note>'
    rival = '<note question="q1">It is in Osaka.<support>moved to Osaka in 2005</support></note>'

    take(episode, SEARCH, f'{unsupported}<answer cites="n">Z</answer>', f"{FOUNDER}{rival}", disputed)
    take(episode, '<answer cites="c3">Osaka</answer>')

    assert vetoes(episode) == [["cited_not_citable", "required_open"], ["conflict_blocking", "required_open"]]
    assert episode.context().endswith(
        "The answer was not accepted: a claim on a question it rests on is contested; "
        "a question the task asks is still open (close it with claims, or give it up).\n"
    )
