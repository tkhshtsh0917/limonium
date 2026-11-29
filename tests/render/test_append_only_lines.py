"""The append-only renderer: what each step adds to the context."""

from __future__ import annotations

from append_only_setup import NOTE, PAGE, QUESTION, URL, open_episode, take

from limonium.contract import QuoteLimits
from limonium.render import guide


def test_the_first_context_is_the_guide_and_the_question() -> None:
    context = open_episode().context()

    assert context == f"{guide(QuoteLimits())}\nQuestion: {QUESTION}\n"


def test_the_guide_states_the_limits_of_the_task() -> None:
    context = open_episode(quote_limits=QuoteLimits(min_characters=20, max_characters=300)).context()

    assert "20 to 300 characters long" in context


def test_a_step_shows_what_the_model_wrote_and_what_came_back() -> None:
    episode = open_episode()

    take(episode, "I will look it up.\n<search>company founder</search>")
    step = episode.context().split("--- Step 1 ---\n")[1]

    assert (
        step
        == f"I will look it up.\n<search>company founder</search>\nSearch: company founder\nDocument {URL}\n{PAGE}\n"
    )


def test_a_search_without_results_says_so() -> None:
    episode = open_episode()

    take(episode, "<search>nothing like it</search>")

    assert episode.context().endswith("Search: nothing like it\nNo results.\n")


def test_a_noted_claim_is_shown_with_the_symbol_to_cite_it_by() -> None:
    episode = open_episode()

    take(episode, "<search>company founder</search>", NOTE)

    assert episode.context().endswith(f"{NOTE}\nNoted c1: The company was founded by X.\nQuote anchored for c1.\n")


def test_questions_are_shown_with_their_symbols() -> None:
    episode = open_episode()

    take(episode, '<question parent="q1">When was it founded?</question><close question="q2"/>')

    assert episode.context().endswith("Opened q2: When was it founded?\nClosed q2 (abandoned).\n")


def test_a_rejection_says_what_was_not_accepted_and_why() -> None:
    episode = open_episode()

    take(
        episode, "<search>company founder</search>", "<note>Y founded it.<support>founded by Y in 2001</support></note>"
    )

    assert episode.context().endswith(
        'Noted c1: Y founded it.\nNot accepted (quote, quote_not_found): "founded by Y in 2001"\n'
    )


def test_a_vetoed_answer_says_why() -> None:
    episode = open_episode()

    take(episode, '<note as="n1">X founded it.</note><answer cites="n1">X</answer>')

    assert episode.context().endswith("The answer was not accepted: it cites a claim that cannot be cited yet.\n")
