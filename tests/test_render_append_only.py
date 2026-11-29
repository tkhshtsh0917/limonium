"""`append_only@0`: the context is the history in order, and it grows by appending."""

from __future__ import annotations

from collections.abc import Sequence

from helpers import rendered_again

from limonium import Completion, Episode, Fetched, Harness, ManualClock, MemoryBlobStore, MemoryLog, Ports, TaskSpec
from limonium.accounting import ByteEstimate
from limonium.contract import Criteria, QuoteLimits
from limonium.render import AppendOnly, guide

QUESTION = "Who founded the company?"
PAGE = "The company was founded by X in 1999. It moved to Osaka in 2005."
URL = "https://example.org/a"
NOTE = "<note>The company was founded by X.<support>founded by X in 1999</support></note>"


class Corpus:
    name = "corpus@1"

    def search(self, query: str) -> Sequence[Fetched]:
        if query != "company founder":
            return []

        return [Fetched(self.name, URL, "example.org", PAGE.encode())]


def open_episode(*, budget: int = 8_000, quote_limits: QuoteLimits | None = None) -> Episode:
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock())
    spec = TaskSpec("task-1", QUESTION, Criteria(0, 1), quote_limits=quote_limits or QuoteLimits())
    harness = Harness(search=Corpus(), renderer=AppendOnly(), context_tokens=budget)

    return Episode.open(spec, ports, harness)


def take(episode: Episode, *outputs: str) -> None:
    for output in outputs:
        episode.context()
        episode.step(Completion(text=output, model="model@1"))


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


def test_each_context_starts_with_the_one_before_it() -> None:
    episode = open_episode()
    contexts = [episode.context()]

    for output in ["<search>company founder</search>", NOTE, "Thinking."]:
        episode.step(Completion(text=output, model="model@1"))
        contexts.append(episode.context())

    assert all(later.startswith(earlier) for earlier, later in zip(contexts, contexts[1:], strict=False))
    assert len(set(contexts)) == len(contexts)


def test_the_oldest_steps_are_left_out_when_the_budget_is_exceeded() -> None:
    head = ByteEstimate().count(f"{guide(QuoteLimits())}\nQuestion: {QUESTION}\n")
    episode = open_episode(budget=head + 30)

    take(episode, "<search>company founder</search>", "Second thoughts.", "Third thoughts.")
    context = episode.context()

    assert "--- Step 1 ---" not in context
    assert (
        "(1 earlier steps are not shown.)\n\n--- Step 2 ---\nSecond thoughts.\n\n--- Step 3 ---\nThird thoughts.\n"
        in context
    )
    assert ByteEstimate().count(context) <= head + 30


def test_the_last_step_is_shown_even_when_it_alone_exceeds_the_budget() -> None:
    episode = open_episode(budget=10)

    take(episode, "First thoughts.", "<search>company founder</search>")
    context = episode.context()

    assert PAGE in context
    assert "First thoughts." not in context


def test_the_estimate_of_a_context_is_the_count_of_its_tokens() -> None:
    episode = open_episode()

    context = episode.context()
    rendered = episode.kernel.entries()[-1].op

    assert rendered.body["tokens_est"] == ByteEstimate().count(context)
    assert rendered.body["renderer"] == "append_only@0+bytes4@1"


def test_every_context_can_be_rendered_again_from_the_log() -> None:
    episode = open_episode()

    take(episode, "<search>company founder</search>", NOTE, "Thinking.")
    pairs = rendered_again(episode.kernel.entries(), episode.kernel.blobs, AppendOnly())

    assert len(pairs) == 3
    assert all(recorded == again for recorded, again in pairs)
