"""The episode: claims and questions are referred to by their symbols."""

from __future__ import annotations

from episode_setup import open_episode, rejections, statuses, take

from limonium.contract import ClaimStatus, QuestionStatus, question_standings


def test_a_quote_can_be_added_to_a_claim_by_its_symbol() -> None:
    episode, _ = open_episode()

    take(
        episode,
        "<search>company founder</search>",
        "<note>The company was founded by X.</note>",
        '<note claim="c1"><support>founded by X in 1999</support></note>',
    )

    assert statuses(episode) == [ClaimStatus.SUPPORTED]


def test_the_agenda_is_kept_through_the_output() -> None:
    episode, _ = open_episode()

    take(
        episode,
        "<search>company founder</search>",
        '<question parent="q1">When was the company founded?</question>'
        "<hypothesis>The founder may have left later.</hypothesis>"
        '<note question="q2">The company was founded in 1999.<support>founded by X in 1999</support></note>'
        "<note>The company moved to Kyoto.</note>",
        '<close question="q2" claims="c1"/><retract claim="c2">It moved to Osaka.</retract>'
        '<question>Where was X born?</question><dead_end question="q3">No source says.</dead_end><close question="q3"/>',
    )
    state = episode.kernel.state
    questions = [standing.status for standing in question_standings(state).values()]

    assert rejections(episode) == []
    assert questions == [QuestionStatus.OPEN, QuestionStatus.ANSWERED, QuestionStatus.ABANDONED]
    assert statuses(episode) == [ClaimStatus.SUPPORTED, ClaimStatus.RETRACTED]
    assert len(state.hypotheses) == len(state.dead_ends) == 1
