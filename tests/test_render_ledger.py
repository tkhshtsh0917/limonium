"""`ledger@0`: the context shows where the task stands, and only the last step as it happened."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from helpers import fields, plain, rendered_again

from limonium import (
    Completion,
    Episode,
    Fetched,
    Harness,
    ManualClock,
    MemoryBlobStore,
    MemoryLog,
    Ports,
    Renderer,
    SourceNotFound,
    TaskSpec,
    TaskView,
)
from limonium.accounting import ByteEstimate, Prices
from limonium.contract import CanonicalValue, Criteria, OpType, QuoteLimits, digest_of, fold, question_id
from limonium.render import Ledger, Rewrite, Selection, guide

TASK = "task-1"
QUESTION = "Who founded the company?"
URL = "https://example.org/a"
PAGE = (
    "The company was founded by X in 1999. It moved to Osaka in 2005. "
    "X led the company until 2010. The company makes industrial robots."
)
RIVAL_URL = "https://example.com/c"
RIVAL_PAGE = "Some say the company was founded by Y in 2001, not by X."
LONG_URL = "https://example.net/history"
OTHER_LONG_URL = "https://example.net/second"
OFFICE_URL = "https://example.org/office"
JUDGE = "judge:nli@1"
LONG_PAGE = (
    "This history starts in 1950. "
    + "Nothing of note. " * 1_200
    + "The robots division opened in 2012."
    + " Nothing more." * 1_200
)

SEARCH = '<search question="q1">company founder</search>'
FOUNDER = '<note question="q1">X founded the company.<support>founded by X in 1999</support></note>'
PARTS = (
    '<question parent="q1">When was it founded?</question>'
    '<question parent="q1">Where is it now?</question>'
    '<question parent="q1">What does it make?</question>'
)
YEAR = '<note question="q2" as="n">It was founded in 1999.<support>founded by X in 1999</support></note><close question="q2" claims="n"/>'
PLACE = '<note question="q3" as="n">It is in Osaka.<support>moved to Osaka in 2005</support></note><close question="q3" claims="n"/>'
PRODUCT = '<note question="q4" as="n">It makes robots.<support>makes industrial robots</support></note><close question="q4" claims="n"/>'
YEAR_QUOTE = f'    "founded by X in 1999" ({URL})'


class Corpus:
    name = "corpus@1"

    def __init__(self) -> None:
        self._answers = {
            "company founder": [(URL, "example.org", PAGE)],
            "founder dispute": [(RIVAL_URL, "example.com", RIVAL_PAGE)],
            "robots division": [(LONG_URL, "example.net", LONG_PAGE)],
            "annual report": [(LONG_URL, "example.net", LONG_PAGE)],
            "company archive": [(URL, "example.org", PAGE), (LONG_URL, "example.net", LONG_PAGE)],
            "head office": [(OFFICE_URL, "example.org", "The head office\nis in Osaka since 2005.")],
            "annual reports": [
                (LONG_URL, "example.net", LONG_PAGE),
                (OTHER_LONG_URL, "example.net", "The second history. " + "Nothing here. " * 2_000),
            ],
        }

    def search(self, query: str) -> Sequence[Fetched]:
        return [Fetched(self.name, url, site, text.encode()) for url, site, text in self._answers.get(query, [])]


class Shelf:
    name = "shelf@1"

    def fetch(self, url: str) -> Fetched:
        if url != LONG_URL:
            raise SourceNotFound(url)

        return Fetched(self.name, url, "example.net", LONG_PAGE.encode())


def open_episode(renderer: Renderer | None = None, *, budget: int = 8_000, min_sources: int = 1) -> Episode:
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock())
    spec = TaskSpec(TASK, QUESTION, Criteria(0, min_sources))
    harness = Harness(search=Corpus(), renderer=renderer or Ledger(), fetch=Shelf(), context_tokens=budget)

    return Episode.open(spec, ports, harness)


def take(episode: Episode, *outputs: str) -> str:
    """Let the model write ``outputs`` one step after another, and return the context that follows."""
    for output in outputs:
        episode.context()
        episode.step(Completion(text=output, model="model@1"))

    return episode.context()


def section(context: str, title: str) -> str:
    return context.split(f"\n{title}:\n")[1].split("\n\n")[0]


def memos(episode: Episode) -> list[Any]:
    rendered = [entry.op for entry in episode.kernel.entries() if entry.op.type is OpType.VIEW_RENDERED]

    return [fields(op).get("memo") for op in rendered]


def view_of(episode: Episode) -> TaskView:
    """The task as a renderer would see it if it were asked again now."""
    return TaskView(episode.kernel.state, episode.kernel.entries(), episode.kernel.blobs)


def last_view(episode: Episode) -> TaskView:
    """The task as the renderer saw it for the last context."""
    before = episode.kernel.entries()[:-1]

    return TaskView(fold(before), before, episode.kernel.blobs)


def test_the_first_context_is_the_guide_and_the_question_as_the_one_open_question() -> None:
    context = open_episode().context()

    assert context == (
        f"{guide(QuoteLimits())}\nQuestion: {QUESTION}\n"
        f"\nOpen questions:\nq1 (open; searches: 0; steps without anything new: 0): {QUESTION}\n"
    )


def test_the_name_says_how_the_renderer_chooses_rewrites_and_counts() -> None:
    renderer = Ledger(selection=Selection.RANKED, rewrite=Rewrite.NEVER, prices=Prices(uncached=5))

    assert renderer.name == "ledger@0+ranked+never+rho5+bytes4@1"
    assert Ledger().name == "ledger@0+greedy+break_even+rho10+bytes4@1"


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


def test_a_step_that_just_fits_its_share_is_shown_whole() -> None:
    renderer = Ledger()
    episode = open_episode(renderer)
    context = take(episode, SEARCH)
    share = ByteEstimate().count(f"\nLast step:\n{context.split(chr(10) + 'Last step:' + chr(10))[1]}")
    fitting = (share * 100 + 39) // 40

    assert renderer.render(last_view(episode), fitting).text.endswith(f"Document {URL}\n{PAGE}\n")
    assert "[...]" in renderer.render(last_view(episode), fitting - 3).text


def test_the_last_step_starts_with_what_the_policy_wrote_whatever_was_called_since() -> None:
    renderer = Ledger()
    episode = open_episode(renderer)
    context = take(episode, f"First thoughts.\n{SEARCH}")
    blobs = episode.kernel.blobs
    judged: dict[str, CanonicalValue] = {
        "role": "judge",
        "model": "nli@1",
        "params_hash": digest_of({}),
        "input_blob": blobs.put(b"Does the passage entail the claim?"),
        "output_blob": blobs.put(b"entails"),
        "tokens_in": 9,
        "tokens_cached": 0,
        "tokens_out": 1,
        "wall_ms": 20,
    }

    episode.kernel.record(OpType.MODEL_CALLED, "kernel", judged)

    assert (
        renderer.render(view_of(episode), 8_000).text.split("\nLast step:\n")[1] == context.split("\nLast step:\n")[1]
    )


def test_a_long_document_is_shown_around_the_words_that_were_searched_for() -> None:
    context = take(open_episode(), "<search>robots division</search>")
    last = context.split("\nLast step:\n")[1]

    assert "The robots division opened in 2012." in last
    assert last.count("[...]") == 2
    assert ByteEstimate().count(f"\nLast step:\n{last}") <= 8_000 * 40 // 100


def test_a_long_document_without_the_words_is_shown_from_its_beginning_as_far_as_its_share_goes() -> None:
    context = take(open_episode(), "<search>annual report</search>")
    last = f"\nLast step:\n{context.split(chr(10) + 'Last step:' + chr(10))[1]}"

    assert "This history starts in 1950. Nothing of note." in last
    assert last.endswith("[...]\n")
    assert 3_198 <= ByteEstimate().count(last) <= 3_200


def test_the_documents_of_a_step_share_what_the_step_may_show() -> None:
    context = take(open_episode(), "<search>annual reports</search>")
    last = f"\nLast step:\n{context.split(chr(10) + 'Last step:' + chr(10))[1]}"

    assert "This history starts in 1950. Nothing of note." in last
    assert "The second history. Nothing here." in last
    assert 3_196 <= ByteEstimate().count(last) <= 3_200


def test_a_short_document_leaves_its_share_to_a_long_one() -> None:
    context = take(open_episode(), "<search>company archive</search>")
    last = f"\nLast step:\n{context.split(chr(10) + 'Last step:' + chr(10))[1]}"

    assert f"Document {URL}\n{PAGE}\nDocument {LONG_URL}\n" in last
    assert 3_196 <= ByteEstimate().count(last) <= 3_200


def test_a_document_that_was_opened_is_shown_around_the_words_of_the_open_questions() -> None:
    episode = open_episode()
    context = take(
        episode, '<question parent="q1">When did the robots division open?</question>', f"<open>{LONG_URL}</open>"
    )

    assert "The robots division opened in 2012." in context.split("\nLast step:\n")[1]


def test_a_quote_from_a_part_that_was_not_shown_is_still_found() -> None:
    episode = open_episode()
    shown = take(episode, "<search>robots division</search>")
    context = take(episode, "<note>It starts in 1950.<support>This history starts in 1950.</support></note>")

    assert "This history starts in 1950." not in shown
    assert "c1 (supported, can be cited): It starts in 1950." in context


def test_a_step_without_documents_is_shown_whole_whatever_the_budget() -> None:
    thoughts = "Thinking it over. " * 50
    context = take(open_episode(budget=10), thoughts)

    assert context.endswith(f"\nLast step:\n{thoughts}\n")


def test_every_context_can_be_rendered_again_from_the_log() -> None:
    for rewrite in Rewrite:
        renderer = Ledger(rewrite=rewrite, prices=Prices(uncached=2))
        episode = open_episode(renderer)

        take(episode, f"{SEARCH}{PARTS}", YEAR, PLACE, PRODUCT, "<search>robots division</search>", *["Thinking."] * 6)
        take(episode, '<retract claim="c1">Wrong year.</retract>', "Thinking.")
        pairs = rendered_again(episode.kernel.entries(), episode.kernel.blobs, renderer)

        assert len(pairs) == 14
        assert all(recorded == again for recorded, again in pairs)


def test_a_fork_carries_the_settled_part_on_from_where_it_branched() -> None:
    episode = open_episode(Ledger(rewrite=Rewrite.NEVER))

    take(episode, f"{SEARCH}{PARTS}", YEAR, PLACE, PRODUCT)
    fork = episode.fork()
    take(episode, "Thinking.")
    take(fork, "Thinking.")

    assert memos(fork)[-1] == memos(episode)[-1]
    assert memos(fork)[-1]["paid"] > 0
