"""The ledger: the settled part, which holds the questions that are closed."""

from __future__ import annotations

from ledger_corpus import FOUNDER, PARTS, PLACE, PRODUCT, QUESTION, SEARCH, TASK, URL, YEAR, YEAR_QUOTE
from ledger_setup import memos, open_episode, section, take

from limonium.contract import QuoteLimits, question_id
from limonium.render import Ledger, Rewrite, guide


def test_a_closed_question_moves_to_the_settled_part_with_its_claim_and_a_quote() -> None:
    context = take(open_episode(), f"{SEARCH}{PARTS}", YEAR)

    assert (
        section(context, "Settled")
        == f"q2 (answered): When was it founded?\n  c1: It was founded in 1999.\n{YEAR_QUOTE}"
    )
    assert "q2" not in section(context, "Open questions")
    assert "c1" not in section(context, "Open questions")
    assert "\nOther claims:\n" not in context


def test_the_settled_part_comes_before_everything_that_changes() -> None:
    context = take(open_episode(), f"{SEARCH}{PARTS}", YEAR)

    assert context.startswith(f"{guide(QuoteLimits())}\nQuestion: {QUESTION}\n\nSettled:\nq2 (answered)")


def test_questions_are_settled_in_the_order_they_were_closed() -> None:
    context = take(open_episode(Ledger(rewrite=Rewrite.ALWAYS)), f"{SEARCH}{PARTS}", PLACE, YEAR)

    assert [line[:2] for line in section(context, "Settled").splitlines() if line.startswith("q")] == ["q3", "q2"]


def test_a_question_given_up_is_settled_without_claims() -> None:
    context = take(open_episode(), f'{PARTS}<close question="q2"/>')

    assert section(context, "Settled") == "q2 (given up): When was it founded?"


def test_the_claims_a_question_was_closed_by_are_shown_in_the_order_they_were_noted() -> None:
    notes = (
        '<note as="b">It makes robots.<support>makes industrial robots</support></note>'
        '<note as="a">It is in Osaka.<support>moved to Osaka in 2005</support></note>'
    )
    context = take(open_episode(), f"{SEARCH}{PARTS}", f'{notes}<close question="q2" claims="a b"/>')

    assert [line.strip()[:2] for line in section(context, "Settled").splitlines() if line.startswith("  c")] == [
        "c1",
        "c2",
    ]


def test_when_no_question_is_open_the_context_asks_whether_the_questions_cover_the_task() -> None:
    context = take(open_episode(), SEARCH, f'{FOUNDER}<close question="q1" claims="c1"/>')

    assert section(context, "Open questions") == (
        "No question is open. Before you answer, check that the questions cover what the task asks."
    )


def test_a_settled_question_is_open_again_when_its_claim_is_withdrawn() -> None:
    episode = open_episode(Ledger(rewrite=Rewrite.NEVER))
    context = take(episode, f"{SEARCH}{PARTS}", YEAR, PLACE, '<retract claim="c1">Wrong year.</retract>')

    assert (
        section(context, "Settled")
        == f'q3 (answered): Where is it now?\n  c2: It is in Osaka.\n    "moved to Osaka in 2005" ({URL})'
    )
    assert "q2 (open again, a claim it was closed by no longer holds; searches: 0;" in section(
        context, "Open questions"
    )
    assert memos(episode)[-1] == {"paid": 0, "settled": [[question_id(TASK, "Where is it now?"), "full"]]}


def test_the_layout_of_the_settled_part_is_recorded_with_the_view() -> None:
    episode = open_episode()

    take(episode, f"{SEARCH}{PARTS}", YEAR)

    assert memos(episode) == [None, None, {"paid": 0, "settled": [[question_id(TASK, "When was it founded?"), "full"]]}]


def test_the_settled_part_grows_by_appending() -> None:
    episode = open_episode(Ledger(rewrite=Rewrite.NEVER))
    contexts = [
        take(episode, f"{SEARCH}{PARTS}", YEAR),
        take(episode, PLACE),
        take(episode, PRODUCT),
        take(episode, "Thinking."),
    ]
    settled = [context.split("\nOpen questions:\n")[0] for context in contexts]

    assert all(later.startswith(earlier) for earlier, later in zip(settled, settled[1:], strict=False))
    assert [part.count(URL) for part in settled] == [1, 2, 3, 3]
