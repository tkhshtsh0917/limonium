"""The episode: answers, and what they may cite."""

from __future__ import annotations

from episode_setup import NOTE, open_episode, rejections, take, types
from helpers import fields

from limonium.contract import OpType


def test_an_answer_may_cite_a_claim_noted_in_the_same_output() -> None:
    episode, ports = open_episode()

    take(episode, "<search>company founder</search>", NOTE + '<answer cites="n1">X founded it.</answer>')
    answer = episode.kernel.state.answer

    assert episode.done
    assert answer is not None
    assert ports.blobs.get(answer.answer_blob) == b"X founded it."
    assert answer.cited == tuple(episode.kernel.state.claims)
    assert types(episode)[-3:] == [OpType.STOP_REQUESTED, OpType.ANSWER_COMMITTED, OpType.TASK_SEALED]


def test_an_answer_that_cites_a_claim_without_support_is_vetoed() -> None:
    episode, _ = open_episode()

    take(episode, '<note as="n1">The company was founded by X.</note><answer cites="n1">X founded it.</answer>')
    veto = episode.kernel.entries()[-1].op

    assert (veto.type, fields(veto)["reasons"]) == (OpType.STOP_VETOED, ["cited_not_citable"])
    assert not episode.done


def test_an_answer_that_cites_something_unknown_is_vetoed() -> None:
    episode, _ = open_episode()

    take(episode, '<answer cites="c9">X founded it.</answer>')
    veto = episode.kernel.entries()[-1].op

    assert (veto.type, fields(veto)["reasons"]) == (OpType.STOP_VETOED, ["unknown_reference"])


def test_an_answer_that_cites_nothing_is_accepted() -> None:
    episode, _ = open_episode()

    take(episode, "<answer>I could not find out.</answer>")

    assert episode.done
    assert episode.kernel.state.answer is not None


def test_what_follows_an_accepted_answer_is_recorded_as_rejected() -> None:
    episode, _ = open_episode()

    take(episode, "<answer>X founded it.</answer><search>company founder</search>")

    assert rejections(episode) == [("search", "after_answer")]
    assert OpType.QUERY_ISSUED not in types(episode)
    assert types(episode)[-1] is OpType.TASK_SEALED


def test_what_follows_a_vetoed_answer_is_carried_out() -> None:
    episode, _ = open_episode()

    take(episode, '<answer cites="c9">X founded it.</answer><search>company founder</search>')

    assert OpType.QUERY_ISSUED in types(episode)
