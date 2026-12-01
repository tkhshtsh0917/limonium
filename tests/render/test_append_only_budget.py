"""The append-only renderer: growing by appending, and what gives way to the budget."""

from __future__ import annotations

from append_only_setup import NOTE, PAGE, QUESTION, open_episode, take
from helpers import rendered_again

from limonium import Completion
from limonium.accounting import ByteEstimate
from limonium.contract import QuoteLimits
from limonium.render import AppendOnly, guide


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


def test_a_context_that_just_fits_its_budget_keeps_every_step() -> None:
    unbounded = open_episode()
    take(unbounded, "First thoughts.", "Second thoughts.")
    whole = unbounded.context()

    episode = open_episode(budget=ByteEstimate().count(whole))
    take(episode, "First thoughts.", "Second thoughts.")

    assert episode.context() == whole


def test_the_last_step_is_shown_even_when_it_alone_exceeds_the_budget_with_its_documents_cut_down() -> None:
    episode = open_episode(budget=10)

    take(episode, "First thoughts.", "<search>company founder</search>")
    context = episode.context()

    assert "--- Step 2 ---\n<search>company founder</search>\nSearch: company founder\n" in context
    assert PAGE not in context and "[...]" in context
    assert "First thoughts." not in context


def test_the_estimate_of_a_context_is_the_count_of_its_tokens() -> None:
    episode = open_episode()

    context = episode.context()
    rendered = episode.kernel.entries()[-1].op

    assert rendered.body["tokens_est"] == ByteEstimate().count(context)
    assert rendered.body["renderer"] == "append_only@2+bytes4@1"


def test_every_context_can_be_rendered_again_from_the_log() -> None:
    episode = open_episode()

    take(episode, "<search>company founder</search>", NOTE, "Thinking.")
    pairs = rendered_again(episode.kernel.entries(), episode.kernel.blobs, AppendOnly())

    assert len(pairs) == 3
    assert all(recorded == again for recorded, again in pairs)
