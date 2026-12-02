"""A running task whose process stopped while it was being opened can be opened again under the same name."""

from __future__ import annotations

from pathlib import Path

import pytest
from running_setup import carried
from task_setup import started, went_on

from limonium.contract import entry_line
from limonium.episode import EpisodeError
from limonium.local import RunningTask, StoredTaskError, load_task


def _stopped_in_its_opening(root: Path, kept: int) -> None:
    """Leave the open log of a task with the first ``kept`` entries of its opening only."""
    with RunningTask(root, "acme") as task:
        entries = list(task.entries()) if started(task) else []

    opening = [entry for entry in entries if entry.op.step == 0][:kept]
    (root / "tasks" / "acme" / "open.jsonl").write_bytes(b"".join(entry_line(entry) + b"\n" for entry in opening))


@pytest.mark.parametrize("kept", [1, 2])
def test_an_opening_that_stopped_is_discarded_and_the_task_is_opened_again(tmp_path: Path, kept: int) -> None:
    _stopped_in_its_opening(tmp_path, kept)

    with RunningTask(tmp_path, "acme") as task:
        with pytest.raises(EpisodeError, match="open it again"):
            went_on(task)

        task.discard_opening()
        episode = started(task)
        carried(episode, 1)
        task.sync()

    assert load_task(tmp_path, "acme").manifest.sealed


def test_an_empty_task_has_nothing_to_discard(tmp_path: Path) -> None:
    with RunningTask(tmp_path, "acme") as task:
        task.discard_opening()
        assert task.entries() == ()


def test_a_task_that_began_its_first_step_is_not_discarded(tmp_path: Path) -> None:
    with RunningTask(tmp_path, "acme") as task:
        carried(started(task), 1, steps=1)
        recorded = list(task.entries())

        with pytest.raises(StoredTaskError, match="began its first step"):
            task.discard_opening()

        assert list(task.entries()) == recorded


def test_an_opening_that_was_synced_is_not_discarded(tmp_path: Path) -> None:
    with RunningTask(tmp_path, "acme") as task:
        started(task)
        task.sync()

        with pytest.raises(StoredTaskError, match="synced"):
            task.discard_opening()

        assert load_task(tmp_path, "acme").manifest.generation == 1


def test_emptying_an_opening_is_on_disk_before_it_returns(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _stopped_in_its_opening(tmp_path, 2)
    synced: list[int] = []
    monkeypatch.setattr("limonium.local.steps.sync_file", synced.append)

    with RunningTask(tmp_path, "acme") as task:
        task.discard_opening()

    assert len(synced) == 1
    assert (tmp_path / "tasks" / "acme" / "open.jsonl").read_bytes() == b""
