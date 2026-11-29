"""The ledger: what the settled part gives up when the budget is tight."""

from __future__ import annotations

from helpers import plain
from ledger_corpus import PARTS, PLACE, PRODUCT, SEARCH, URL, YEAR, YEAR_QUOTE
from ledger_setup import last_view, open_episode, section, take, view_of

from limonium.accounting import ByteEstimate
from limonium.render import Ledger, Rewrite


def test_a_context_that_just_fits_keeps_its_settled_part() -> None:
    renderer = Ledger(rewrite=Rewrite.NEVER)
    episode = open_episode(renderer)
    context = take(episode, f"{SEARCH}{PARTS}", YEAR, PLACE, PRODUCT, "Thinking.")

    assert renderer.render(last_view(episode), ByteEstimate().count(context)).text == context


def test_the_settled_part_gives_up_its_older_quotes_when_the_budget_is_tight() -> None:
    renderer = Ledger(rewrite=Rewrite.NEVER)
    episode = open_episode(renderer)
    context = take(episode, f"{SEARCH}{PARTS}", YEAR, PLACE, PRODUCT, "Thinking.")
    tight = renderer.render(last_view(episode), ByteEstimate().count(context) - 1)

    assert section(tight.text, "Settled").count(URL) == 2
    assert YEAR_QUOTE not in tight.text
    assert plain(tight.memo)["paid"] == 0
    assert [form for _, form in plain(tight.memo)["settled"]] == ["brief", "full", "full"]


def test_the_settled_part_gives_up_all_its_quotes_when_the_budget_is_tighter_still() -> None:
    renderer = Ledger(rewrite=Rewrite.ALWAYS)
    episode = open_episode(renderer)
    context = take(episode, f"{SEARCH}{PARTS}", YEAR, PLACE, PRODUCT, "Thinking.")
    tight = renderer.render(last_view(episode), ByteEstimate().count(context) - 1)

    assert URL not in section(tight.text, "Settled")
    assert "c3: It makes robots." in section(tight.text, "Settled")
    assert [form for _, form in plain(tight.memo)["settled"]] == ["brief", "brief", "brief"]


def test_a_settled_part_without_quotes_is_carried_on_as_it_is() -> None:
    renderer = Ledger(rewrite=Rewrite.NEVER)
    episode = open_episode(renderer, budget=1)
    context = take(episode, f"{SEARCH}{PARTS}", YEAR, PLACE)
    roomy = renderer.render(view_of(episode), 8_000)

    assert URL not in section(context, "Settled")
    assert section(roomy.text, "Settled") == section(context, "Settled")
