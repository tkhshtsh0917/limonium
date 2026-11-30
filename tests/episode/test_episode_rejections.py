"""The episode: what cannot be read or carried out is recorded as rejected."""

from __future__ import annotations

from episode_setup import NOTE, open_episode, rejections, statuses, take, types
from helpers import fields

from limonium.contract import OpType, QuestionStatus, question_standings


def test_output_that_cannot_be_read_is_recorded_as_rejected() -> None:
    episode, _ = open_episode()

    take(episode, "<search>company founder")

    assert rejections(episode) == [("output", "malformed_element")]


def test_output_cut_off_while_the_model_was_thinking_is_neither_carried_out_nor_rejected() -> None:
    episode, _ = open_episode()

    take(episode, "<think>I could <search>company founder</search> and then <answer>X")

    assert types(episode, since=2) == [OpType.VIEW_RENDERED, OpType.MODEL_CALLED]


def test_a_note_for_a_question_that_does_not_exist_is_rejected_whole() -> None:
    episode, _ = open_episode()

    take(
        episode,
        "<search>company founder</search>",
        '<note question="q7">The company was founded by X.<support>founded by X in 1999</support></note>',
    )

    assert rejections(episode) == [("note", "unknown_reference")]
    assert statuses(episode) == []


def test_a_name_given_in_one_output_means_nothing_in_the_next() -> None:
    episode, _ = open_episode()

    take(episode, "<search>company founder</search>", NOTE, '<answer cites="n1">X founded it.</answer>')
    veto = episode.kernel.entries()[-1].op

    assert (veto.type, fields(veto)["reasons"]) == (OpType.STOP_VETOED, ["unknown_reference"])


def test_closing_a_question_by_a_claim_without_support_is_recorded_as_rejected() -> None:
    episode, _ = open_episode()

    take(episode, "<note>The company was founded by X.</note>", '<close question="q1" claims="c1"/>')
    (question,) = question_standings(episode.kernel.state).values()

    assert rejections(episode) == [("close", "claims_not_citable")]
    assert question.status is QuestionStatus.OPEN


def test_output_that_is_not_valid_text_is_stored_and_read_with_the_damage_replaced() -> None:
    episode, ports = open_episode()

    take(episode, "<search>company \ud800 founder</search>")
    call = next(entry.op for entry in episode.kernel.entries() if entry.op.type is OpType.MODEL_CALLED)
    issued = next(entry.op for entry in episode.kernel.entries() if entry.op.type is OpType.QUERY_ISSUED)

    assert ports.blobs.get(str(call.body["output_blob"])) == b"<search>company ? founder</search>"
    assert issued.body["text"] == "company ? founder"
