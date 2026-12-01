"""A task goes on after its process stopped: the step it stopped in ends there, and the next context begins the next."""

from __future__ import annotations

import pytest
from resume_setup import CASE, drive, first_step_begins, resumed, stopped_at, whole_length

from limonium.contract import OpType, state_hash
from limonium.episode import EpisodeError


def _types(entries: object) -> list[OpType]:
    return [entry.op.type for entry in entries]  # type: ignore[attr-defined]


def test_a_task_goes_on_from_any_entry_its_process_stopped_after_and_comes_to_an_end() -> None:
    for last in range(first_step_begins(), whole_length()):
        entries, ports = stopped_at(last)
        episode = resumed(entries, ports)
        drive(episode)
        again = episode.kernel.entries()

        assert again[:last] == entries
        assert again[last].op.type is OpType.RUN_RESUMED
        assert episode.done, last


def test_a_task_that_had_not_begun_its_first_step_is_not_resumed() -> None:
    for last in range(1, first_step_begins()):
        entries, ports = stopped_at(last)

        with pytest.raises(EpisodeError, match="open it again"):
            resumed(entries, ports)


def test_the_step_a_task_stopped_in_is_over_and_the_next_context_begins_the_next_step() -> None:
    last = next(
        entry.seq for entry in stopped_at(10**6)[0] if entry.op.type is OpType.MODEL_CALLED and entry.op.step == 2
    )
    entries, ports = stopped_at(last)
    episode = resumed(entries, ports)
    episode.context()
    rendered = episode.kernel.entries()[-1]

    assert (rendered.op.type, rendered.op.step) == (OpType.VIEW_RENDERED, 3)


def test_a_task_that_was_sealed_goes_on_with_nothing_recorded() -> None:
    entries, ports = stopped_at(10**6)
    episode = resumed(entries, ports)

    assert episode.done
    assert episode.kernel.entries() == entries


def test_a_task_that_stopped_after_its_answer_or_in_its_last_step_is_sealed() -> None:
    whole, _ = stopped_at(10**6)
    answered = next(entry.seq for entry in whole if entry.op.type is OpType.ANSWER_COMMITTED)
    last_step = next(entry.seq for entry in whole if entry.op.step == len(CASE.outputs))

    for last in (answered, last_step):
        entries, ports = stopped_at(last)
        episode = resumed(entries, ports)

        assert episode.done
        assert _types(episode.kernel.entries()[last:]) == [OpType.RUN_RESUMED, OpType.TASK_SEALED]


def test_a_task_that_stopped_after_its_answer_before_its_last_step_is_sealed() -> None:
    more = len(CASE.outputs) + 3
    whole, _ = stopped_at(10**6, more)
    answered = next(entry for entry in whole if entry.op.type is OpType.ANSWER_COMMITTED)
    entries, ports = stopped_at(answered.seq, more)
    episode = resumed(entries, ports, more)

    assert answered.op.step < more
    assert episode.done


def test_going_on_changes_nothing_in_the_state_but_its_position() -> None:
    entries, ports = stopped_at(first_step_begins() + 2)
    before = resumed(entries[:-1], ports)
    episode = resumed(entries, ports)

    assert state_hash(before.kernel.state) != state_hash(episode.kernel.state)
    assert episode.kernel.state.seq == len(entries) + 1
    assert episode.kernel.state.claims == before.kernel.state.claims
