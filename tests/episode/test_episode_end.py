"""The episode: how it ends, how it forks, and that it is deterministic."""

from __future__ import annotations

import pytest
from episode_setup import MODEL, NOTE, open_episode, statuses, take, types

from limonium import Completion, EpisodeError
from limonium.contract import ClaimStatus, OpType, blob_id, entry_line, fold, state_hash


def test_an_episode_ends_without_an_answer_when_its_steps_run_out() -> None:
    episode, _ = open_episode(max_steps=2)

    take(episode, "<search>company founder</search>", "Still thinking.")

    assert episode.done
    assert episode.kernel.state.answer is None
    assert episode.kernel.step == 2


def test_nothing_is_asked_of_an_episode_that_has_ended() -> None:
    episode, _ = open_episode()
    take(episode, "<answer>X founded it.</answer>")

    with pytest.raises(EpisodeError):
        episode.context()

    with pytest.raises(EpisodeError):
        episode.step(Completion(text="More.", model=MODEL))


def test_a_fork_continues_from_the_same_context_on_its_own() -> None:
    episode, _ = open_episode()
    take(episode, "<search>company founder</search>")
    context = episode.context()
    fork = episode.fork()

    fork.step(Completion(text=NOTE + '<answer cites="n1">X founded it.</answer>', model=MODEL))
    episode.step(Completion(text="<note>The company moved to Osaka.</note>", model=MODEL))

    assert fork.done and not episode.done
    assert statuses(fork) == [ClaimStatus.SUPPORTED]
    assert statuses(episode) == [ClaimStatus.NOTED]
    assert types(fork).count(OpType.VIEW_RENDERED) == 2
    assert fork.kernel.entries()[: len(episode.kernel.entries()) - 2] == episode.kernel.entries()[:-2]
    assert context == fork.kernel.blobs.get(blob_id(context.encode())).decode()


def test_the_same_outputs_give_the_same_log_and_the_same_contexts() -> None:
    outputs = [
        "<search>company founder</search>",
        NOTE,
        '<search>who is X</search><answer cites="c1">X founded it.</answer>',
    ]
    first, _ = open_episode()
    second, _ = open_episode()

    take(first, *outputs)
    take(second, *outputs)

    assert [entry_line(entry) for entry in first.kernel.entries()] == [
        entry_line(entry) for entry in second.kernel.entries()
    ]
    assert state_hash(fold(first.kernel.entries())) == state_hash(second.kernel.state)
