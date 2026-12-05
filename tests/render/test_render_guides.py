"""Renderers with another guide than the standard one, or none: what the context starts with, and what the log records."""

from __future__ import annotations

import pytest
from end_to_end_cases import CASES
from world import drive, open_task, scripted

from limonium.contract import QuoteLimits
from limonium.gates import WindowDetection
from limonium.render import NO_GUIDE, STANDARD_GUIDE, AppendOnly, Ledger, TextGuide, guide
from limonium.replay import replay
from limonium.trajectory import TrajectoryError, check_views

QUESTION = CASES[0].question
SHORT = TextGuide(
    "short@1", "Search, note with quotes of {min_characters} to {max_characters} characters, answer. {kept}"
)


def test_the_standard_guide_leaves_the_names_of_the_renderers_as_they_were() -> None:
    assert AppendOnly(guide=STANDARD_GUIDE).name == AppendOnly().name == "append_only@3+bytes4@1"
    assert Ledger(guide=STANDARD_GUIDE).name == Ledger().name == "ledger@2+greedy+break_even+rho10+bytes4@1"
    assert STANDARD_GUIDE.text(QuoteLimits()) == guide(QuoteLimits())


@pytest.mark.parametrize(
    "renderer", [AppendOnly(guide=NO_GUIDE), Ledger(guide=NO_GUIDE)], ids=["append_only", "ledger"]
)
def test_without_a_guide_a_context_starts_with_the_question(renderer: AppendOnly | Ledger) -> None:
    episode, _ = open_task(QUESTION, renderer=renderer)

    assert episode.context().startswith(f"Question: {QUESTION}\n")
    assert renderer.name.endswith("+guide:none")


def test_another_guide_is_shown_with_the_limits_filled_in_and_named_by_the_renderer() -> None:
    limits = QuoteLimits()
    episode, _ = open_task(QUESTION, renderer=Ledger(guide=SHORT))
    expected = f"quotes of {limits.min_characters} to {limits.max_characters} characters, answer. {{kept}}"

    assert expected in episode.context()
    assert Ledger(guide=SHORT).name.endswith("+guide:short@1")


def test_a_guide_named_like_the_standard_one_is_still_told_apart_from_it() -> None:
    assert AppendOnly(guide=TextGuide("standard", "")).name == "append_only@3+bytes4@1+guide:standard"


@pytest.mark.parametrize("name", ["", "Short", "two words", "a+b", "-dash"])
def test_a_guide_must_have_a_plain_name(name: str) -> None:
    with pytest.raises(ValueError, match="cannot be named"):
        TextGuide(name, "")


def test_a_task_rendered_without_a_guide_replays_only_with_the_same_renderer() -> None:
    case = CASES[0]
    episode, ports = open_task(case.question, renderer=Ledger(guide=NO_GUIDE), max_steps=len(case.outputs))
    drive(episode, scripted(case.outputs))
    entries = episode.kernel.entries()

    check_views(entries, ports.blobs, Ledger(guide=NO_GUIDE), WindowDetection())
    replay(entries, ports.blobs, Ledger(guide=NO_GUIDE), WindowDetection())

    with pytest.raises(TrajectoryError, match="opened with the renderer"):
        check_views(entries, ports.blobs, Ledger(), WindowDetection())

    assert episode.kernel.state.answer is not None
