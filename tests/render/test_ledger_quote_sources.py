"""The ledger: which quotes can be shown for a claim at all."""

from __future__ import annotations

from ledger_corpus import FOUNDER, QUESTION, SEARCH, URL
from ledger_setup import open_episode, section, take

from limonium.contract import OpType

JUDGE = "judge:nli@1"


def test_a_quote_is_chosen_for_each_claim_on_its_own() -> None:
    notes = (
        '<note question="q1">X founded it.<support>founded by X in 1999</support></note>'
        '<note question="q1">It dates from 1999.<support>founded by X in 1999</support></note>'
    )
    # A fifth of 70 tokens is room for the quote once.
    context = take(open_episode(budget=70, min_sources=2), SEARCH, notes)

    assert section(context, "Open questions").count('+ "founded by X in 1999"') == 1


def test_a_quote_that_a_judge_found_to_say_nothing_about_the_claim_is_not_shown() -> None:
    episode = open_episode()

    take(episode, SEARCH, FOUNDER)
    (claim,) = episode.kernel.state.claims
    verdict = {"claim_id": claim, "span_id": episode.kernel.state.claims[claim].links[0].span_id, "verdict": "neutral"}
    episode.kernel.record(OpType.LINK_JUDGED, JUDGE, {**verdict, "score": 5_000, "tier": 1})
    context = take(episode, "Thinking.")

    assert section(context, "Open questions").endswith("  c1 (quoted, cannot be cited yet): X founded the company.")


def test_a_claim_supported_through_its_equal_has_no_quote_of_its_own() -> None:
    episode = open_episode()

    take(episode, SEARCH, f'{FOUNDER}<note question="q1">X started the company.</note>')
    a, b = sorted(episode.kernel.state.claims)
    episode.kernel.record(OpType.CLAIMS_EQUATED, JUDGE, {"a": a, "b": b, "score": 9_500, "tier": 1})
    open_part = section(take(episode, "Thinking."), "Open questions")
    settled = section(take(episode, '<close question="q1" claims="c2"/>'), "Settled")

    assert open_part.endswith("  c2 (supported, can be cited): X started the company.")
    assert settled == f"q1 (answered): {QUESTION}\n  c2: X started the company."


def test_a_settled_claim_is_shown_with_a_quote_that_supports_it() -> None:
    episode = open_episode()
    notes = (
        '<note question="q1">X founded the company.<refute>founded by Y in 2001, not by X</refute>'
        "<support>founded by X in 1999</support></note>"
    )

    take(episode, SEARCH, "<search>founder dispute</search>", notes)
    (claim,) = episode.kernel.state.claims
    ruling = {"claims": [claim], "kept": [claim], "rationale_text": "The registry names X."}
    episode.kernel.record(OpType.CONFLICT_RESOLVED, JUDGE, ruling)
    context = take(episode, '<close question="q1" claims="c1"/>')

    assert (
        section(context, "Settled")
        == f'q1 (answered): {QUESTION}\n  c1: X founded the company.\n    "founded by X in 1999" ({URL})'
    )
