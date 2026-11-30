"""The plain baseline names the parts of the question at its head, which stays the same from step to step."""

from __future__ import annotations

from end_to_end_cases import CASES
from world import open_task, scripted

from limonium.render import AppendOnly


def test_the_parts_of_the_question_follow_it_and_every_context_starts_with_the_one_before() -> None:
    case = CASES[1]
    episode, _ = open_task(case.question, *case.parts, renderer=AppendOnly(), max_steps=len(case.outputs))
    policy, contexts = scripted(case.outputs), []

    while not episode.done:
        contexts.append(episode.context())
        episode.step(policy(contexts[-1]))

    parts = f"Question: {case.question}\nParts of the question, each to be closed before it is answered:\nq2: {case.parts[0]}\n"

    assert parts in contexts[0]
    assert all(later.startswith(earlier) for earlier, later in zip(contexts, contexts[1:], strict=False))


def test_a_question_without_parts_is_shown_alone() -> None:
    episode, _ = open_task(CASES[0].question, renderer=AppendOnly())

    assert episode.context().endswith(f"Question: {CASES[0].question}\n")
