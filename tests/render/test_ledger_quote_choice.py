"""The ledger: which quotes are shown when not all of them fit."""

from __future__ import annotations

from ledger_corpus import FOUNDER, RIVAL_URL, SEARCH, URL
from ledger_setup import open_episode, section, take

from limonium.render import Ledger, Selection


def test_a_quote_that_a_claim_needs_is_shown_whatever_the_budget() -> None:
    notes = '<note question="q1">X founded the company.<support>founded by X in 1999</support><support>X led the company until 2010</support></note>'
    greedy = take(open_episode(Ledger(selection=Selection.GREEDY), budget=10), SEARCH, notes)
    ranked = take(open_episode(Ledger(selection=Selection.RANKED), budget=10), SEARCH, notes)

    assert section(greedy, "Open questions").endswith(
        f'    + "founded by X in 1999" ({URL})\n    (1 more quotes not shown)'
    )
    assert section(ranked, "Open questions").endswith("X founded the company.\n    (2 more quotes not shown)")


def test_both_sides_of_a_contested_claim_are_shown_whatever_the_budget() -> None:
    against = '<note claim="c1"><refute>founded by Y in 2001, not by X</refute></note>'
    context = take(open_episode(budget=10), SEARCH, FOUNDER, "<search>founder dispute</search>", against)

    assert f'    + "founded by X in 1999" ({URL})\n    - "founded by Y in 2001, not by X" ({RIVAL_URL})' in context


def test_the_greedy_choice_spreads_quotes_over_claims_where_the_ranked_one_takes_the_newest() -> None:
    notes = (
        '<note question="q1">X founded and led it.<support>founded by X in 1999</support>'
        "<support>X led the company until 2010</support></note>"
        '<note question="q1">It moved and makes robots.<support>moved to Osaka in 2005</support>'
        "<support>makes industrial robots</support></note>"
    )
    # A fifth of 125 tokens is room for two of the four quotes. With two sources required, no quote is needed.
    greedy = take(open_episode(Ledger(selection=Selection.GREEDY), budget=125, min_sources=2), SEARCH, notes)
    ranked = take(open_episode(Ledger(selection=Selection.RANKED), budget=125, min_sources=2), SEARCH, notes)

    assert section(greedy, "Open questions").splitlines()[1:] == [
        "  c1 (quoted, cannot be cited yet): X founded and led it.",
        f'    + "founded by X in 1999" ({URL})',
        "    (1 more quotes not shown)",
        "  c2 (quoted, cannot be cited yet): It moved and makes robots.",
        f'    + "moved to Osaka in 2005" ({URL})',
        "    (1 more quotes not shown)",
    ]
    assert section(ranked, "Open questions").splitlines()[1:] == [
        "  c1 (quoted, cannot be cited yet): X founded and led it.",
        "    (2 more quotes not shown)",
        "  c2 (quoted, cannot be cited yet): It moved and makes robots.",
        f'    + "moved to Osaka in 2005" ({URL})',
        f'    + "makes industrial robots" ({URL})',
    ]


def test_a_quote_for_an_open_question_weighs_more_than_a_newer_one_for_another_claim() -> None:
    notes = (
        '<note question="q1">X led it.<support>X led the company until 2010</support></note>'
        "<note>It moved to Osaka.<support>moved to Osaka in 2005</support></note>"
    )
    # A fifth of 70 tokens is room for one quote, and the one for the open question is the longer.
    context = take(open_episode(Ledger(selection=Selection.RANKED), budget=70, min_sources=2), SEARCH, notes)

    assert f'    + "X led the company until 2010" ({URL})' in section(context, "Open questions")
    assert section(context, "Other claims").endswith("It moved to Osaka.\n  (1 more quotes not shown)")


def test_the_quotes_of_a_contested_claim_weigh_as_much_as_those_for_an_open_question() -> None:
    notes = (
        "<note>X founded the company.<support>founded by X in 1999</support>"
        "<refute>founded by Y in 2001, not by X</refute></note>"
        "<note>It moved to Osaka.<support>moved to Osaka in 2005</support></note>"
    )
    # A fifth of 130 tokens is room for the two quotes of the contested claim, not for a third.
    renderer = Ledger(selection=Selection.RANKED)
    context = take(open_episode(renderer, budget=130), SEARCH, "<search>founder dispute</search>", notes)

    assert section(context, "Other claims") == (
        "c1 (contested): X founded the company.\n"
        f'  + "founded by X in 1999" ({URL})\n'
        f'  - "founded by Y in 2001, not by X" ({RIVAL_URL})\n'
        "c2 (supported, can be cited): It moved to Osaka.\n"
        "  (1 more quotes not shown)"
    )


def test_a_claim_for_no_open_question_needs_no_quote() -> None:
    context = take(
        open_episode(budget=10), SEARCH, "<note>It moved to Osaka.<support>moved to Osaka in 2005</support></note>"
    )

    assert (
        section(context, "Other claims")
        == "c1 (supported, can be cited): It moved to Osaka.\n  (1 more quotes not shown)"
    )
