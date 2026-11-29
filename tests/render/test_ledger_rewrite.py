"""The ledger: when the settled part is rewritten, and what a rewrite keeps."""

from __future__ import annotations

from ledger_corpus import PARTS, PLACE, PRODUCT, SEARCH, URL, YEAR, YEAR_QUOTE
from ledger_setup import memos, open_episode, section, take, view_of

from limonium.accounting import ByteEstimate, Prices
from limonium.render import Ledger, Rewrite


def test_never_keeps_every_quote_and_adds_up_what_carrying_them_costs() -> None:
    episode = open_episode(Ledger(rewrite=Rewrite.NEVER))
    context = take(episode, f"{SEARCH}{PARTS}", YEAR, PLACE, PRODUCT, "Thinking.", "Thinking.")
    carried = ByteEstimate().count(f"{YEAR_QUOTE}\n")

    assert YEAR_QUOTE in section(context, "Settled")
    assert [memo["paid"] for memo in memos(episode)[-3:]] == [carried, 2 * carried, 3 * carried]


def test_always_keeps_the_quotes_of_the_two_latest_answers_only() -> None:
    episode = open_episode(Ledger(rewrite=Rewrite.ALWAYS))
    context = take(episode, f"{SEARCH}{PARTS}", YEAR, PLACE, PRODUCT)

    assert section(context, "Settled") == (
        "q2 (answered): When was it founded?\n  c1: It was founded in 1999.\n"
        f'q3 (answered): Where is it now?\n  c2: It is in Osaka.\n    "moved to Osaka in 2005" ({URL})\n'
        f'q4 (answered): What does it make?\n  c3: It makes robots.\n    "makes industrial robots" ({URL})'
    )
    assert [form for _, form in memos(episode)[-1]["settled"]] == ["brief", "full", "full"]


def test_a_question_given_up_does_not_count_among_the_latest_answers() -> None:
    episode = open_episode(Ledger(rewrite=Rewrite.ALWAYS))
    context = take(episode, f"{SEARCH}{PARTS}", YEAR, PLACE, '<close question="q4"/>')

    assert section(context, "Settled").count(URL) == 2


def test_break_even_carries_a_quote_on_until_carrying_has_cost_as_much_as_a_rewrite() -> None:
    episode = open_episode(Ledger(rewrite=Rewrite.BREAK_EVEN, prices=Prices(uncached=2)))
    contexts = [take(episode, f"{SEARCH}{PARTS}", YEAR, PLACE, PRODUCT)]
    contexts += [take(episode, "Thinking.") for _ in range(8)]
    kept = [YEAR_QUOTE in section(context, "Settled") for context in contexts]
    paid = [memo["paid"] for memo in memos(episode)[-len(contexts) :]]
    rewritten = kept.index(False)

    assert 1 < rewritten < len(contexts) - 1
    assert not any(kept[rewritten:])
    assert paid[:rewritten] == [ByteEstimate().count(f"{YEAR_QUOTE}\n") * steps for steps in range(1, rewritten + 1)]
    assert set(paid[rewritten:]) == {0}


def test_break_even_waits_longer_the_more_new_input_costs() -> None:
    episode = open_episode(Ledger(rewrite=Rewrite.BREAK_EVEN, prices=Prices(uncached=10)))

    take(episode, f"{SEARCH}{PARTS}", YEAR, PLACE, PRODUCT)
    context = take(episode, *["Thinking."] * 8)

    assert YEAR_QUOTE in section(context, "Settled")


def test_a_renderer_does_not_take_up_what_another_one_remembered() -> None:
    episode = open_episode(Ledger(rewrite=Rewrite.NEVER))

    take(episode, f"{SEARCH}{PARTS}", YEAR, PLACE, PRODUCT, "Thinking.")
    other = Ledger(rewrite=Rewrite.BREAK_EVEN, prices=Prices(uncached=1_000))

    # With nothing carried so far, laying the part out compactly costs nothing extra.
    assert YEAR_QUOTE not in other.render(view_of(episode), 8_000).text
