"""The ledger: what a context holds, from the first one on."""

from __future__ import annotations

from ledger_corpus import FOUNDER, PAGE, QUESTION, SEARCH, URL
from ledger_setup import open_episode, section, take

from limonium.accounting import ByteEstimate, Prices
from limonium.contract import OpType, QuoteLimits
from limonium.render import Ledger, Rewrite, Selection, guide


def test_the_first_context_is_the_guide_and_the_question_as_the_one_open_question() -> None:
    context = open_episode().context()

    assert context == (
        f"{guide(QuoteLimits())}\nQuestion: {QUESTION}\n"
        f"\nOpen questions:\nq1 (open; searches: 0; steps without anything new: 0): {QUESTION}\n"
    )


def test_the_name_says_how_the_renderer_chooses_rewrites_and_counts() -> None:
    renderer = Ledger(selection=Selection.RANKED, rewrite=Rewrite.NEVER, prices=Prices(uncached=5))

    assert renderer.name == "ledger@2+ranked+never+rho5+bytes4@1"
    assert Ledger().name == "ledger@2+greedy+break_even+rho10+bytes4@1"


def test_the_estimate_of_a_context_is_the_count_of_its_tokens() -> None:
    episode = open_episode()
    context = take(episode, SEARCH)

    assert episode.kernel.entries()[-1].op.body["tokens_est"] == ByteEstimate().count(context)


def test_a_claim_is_shown_under_its_question_with_where_it_stands_and_its_quote() -> None:
    context = take(open_episode(), SEARCH, FOUNDER)

    assert section(context, "Open questions") == (
        f"q1 (open; searches: 1; steps without anything new: 1): {QUESTION}\n"
        "  c1 (supported, can be cited): X founded the company.\n"
        f'    + "founded by X in 1999" ({URL})'
    )


def test_only_the_last_step_is_shown_as_it_happened() -> None:
    context = take(open_episode(), f"First thoughts.\n{SEARCH}", "Second thoughts.")

    assert context.endswith("\nLast step:\nSecond thoughts.\n")
    assert "First thoughts." not in context
    assert PAGE not in context


def test_the_last_step_shows_what_the_model_wrote_and_what_came_back() -> None:
    context = take(open_episode(), f"First thoughts.\n{SEARCH}")

    assert context.endswith(
        f"\nLast step:\nFirst thoughts.\n{SEARCH}\nSearch: company founder\nDocument {URL}\n{PAGE}\n"
    )


def test_the_searches_so_far_stay_in_view() -> None:
    context = take(open_episode(), SEARCH, "<search>no such thing</search>", SEARCH)

    assert section(context, "Searches so far") == (
        "- company founder (results: 1, new: 0; searched 2 times)\n- no such thing (results: 0, new: 0)"
    )


def test_a_search_found_to_lead_nowhere_says_why() -> None:
    episode = open_episode()

    take(episode, SEARCH)
    query = next(iter(episode.kernel.state.queries))
    episode.kernel.record(
        OpType.DEAD_END_NOTED, "policy:model@1", {"target": query, "reason_text": "Only press releases."}
    )
    context = take(episode, "Thinking.")

    assert (
        section(context, "Searches so far") == "- company founder (results: 1, new: 1; dead end: Only press releases.)"
    )


def test_a_question_found_to_lead_nowhere_says_why() -> None:
    context = take(open_episode(), '<dead_end question="q1">No registry lists it.</dead_end>')

    assert section(context, "Open questions").endswith(f"{QUESTION}\n  Dead end: No registry lists it.")
