"""The ledger: where a claim is listed, and what its line says about it."""

from __future__ import annotations

from ledger_corpus import FOUNDER, OFFICE_URL, PARTS, RIVAL_URL, SEARCH, URL, YEAR
from ledger_setup import open_episode, section, take

from limonium import Fetched
from limonium.render import Ledger, Selection


def test_a_claim_for_no_open_question_is_listed_with_the_other_claims() -> None:
    context = take(open_episode(), SEARCH, "<note>It moved to Osaka.<support>moved to Osaka in 2005</support></note>")

    assert section(context, "Other claims") == (
        f'c1 (supported, can be cited): It moved to Osaka.\n  + "moved to Osaka in 2005" ({URL})'
    )
    assert "c1" not in section(context, "Open questions")


def test_a_claim_for_a_closed_question_that_did_not_close_it_is_listed_with_the_other_claims() -> None:
    extra = '<note question="q2">It is older than its move.<support>moved to Osaka in 2005</support></note>'
    context = take(open_episode(), f"{SEARCH}{PARTS}", f"{extra}{YEAR}")

    assert section(context, "Other claims").startswith("c1 (supported, can be cited): It is older than its move.")


def test_a_claim_without_a_quote_says_so() -> None:
    context = take(open_episode(), "<note>It moved to Osaka.</note>")

    assert section(context, "Other claims") == "c1 (no quote yet): It moved to Osaka."


def test_a_claim_with_too_few_sources_says_that_it_cannot_be_cited_yet() -> None:
    context = take(open_episode(min_sources=2), SEARCH, FOUNDER)

    assert "  c1 (quoted, cannot be cited yet): X founded the company." in section(context, "Open questions")


def test_a_contested_claim_shows_the_quotes_for_and_against_it() -> None:
    against = '<note claim="c1"><refute>founded by Y in 2001, not by X</refute></note>'
    context = take(open_episode(), SEARCH, FOUNDER, "<search>founder dispute</search>", against)

    assert section(context, "Open questions").endswith(
        "  c1 (contested): X founded the company.\n"
        f'    + "founded by X in 1999" ({URL})\n'
        f'    - "founded by Y in 2001, not by X" ({RIVAL_URL})'
    )


def test_a_claim_whose_source_has_changed_says_so() -> None:
    episode = open_episode()

    take(episode, SEARCH, FOUNDER)
    episode.kernel.record_source(Fetched("corpus@1", URL, "example.org", b"The page was rewritten."))
    context = take(episode, "Thinking.")

    assert section(context, "Open questions").endswith("  c1 (its source has changed): X founded the company.")


def test_a_withdrawn_claim_is_named_and_no_longer_shown() -> None:
    context = take(open_episode(), SEARCH, FOUNDER, '<retract claim="c1">Not sure.</retract>')

    assert section(context, "Other claims") == "Withdrawn: c1"
    assert "X founded the company." not in context.split("\nLast step:\n")[0]


def test_an_idea_without_a_source_is_listed_apart_from_the_claims() -> None:
    context = take(open_episode(), "<hypothesis>Y may have been a co-founder.</hypothesis>")

    assert section(context, "Ideas without a source") == "h1: Y may have been a co-founder."
    assert "\nOther claims:\n" not in context


def test_a_quote_is_shown_on_one_line() -> None:
    note = "<note>The office is in Osaka.<support>The head office is in Osaka</support></note>"
    context = take(open_episode(), "<search>head office</search>", note)

    assert f'  + "The head office is in Osaka" ({OFFICE_URL})' in section(context, "Other claims")


def test_one_passage_quoted_for_and_against_a_claim_is_two_quotes() -> None:
    note = (
        "<note>X founded the company.<support>founded by X in 1999</support>"
        "<refute>founded by X in 1999</refute></note>"
    )
    # A fifth of 60 tokens is room for the quote once, and the ranked choice takes the newer.
    context = take(open_episode(Ledger(selection=Selection.RANKED), budget=60), SEARCH, note)

    assert section(context, "Other claims") == (
        f'c1 (contested): X founded the company.\n  - "founded by X in 1999" ({URL})\n  (1 more quotes not shown)'
    )
