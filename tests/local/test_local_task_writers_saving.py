"""A task that a running task holds is written by nobody else, and a sync stops when its generations moved."""

from __future__ import annotations

from pathlib import Path

import pytest
from running_setup import carried
from task_setup import started

from limonium.local import RunningTask, StoredTaskError, load_task, save_task


def test_a_task_held_by_a_running_task_is_not_saved_over(tmp_path: Path) -> None:
    with RunningTask(tmp_path, "acme") as task:
        episode = started(task)
        carried(episode, 1, steps=1)

        with pytest.raises(StoredTaskError, match="another writer"):
            save_task(tmp_path, "acme", list(task.entries()), task.blobs)

        assert not (tmp_path / "tasks" / "acme" / "manifest").exists()
        carried(episode, 1, steps=1)
        task.sync()

    assert load_task(tmp_path, "acme").manifest.generation == 1


def test_a_sync_stops_and_changes_nothing_when_another_writer_wrote_a_generation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory = tmp_path / "tasks" / "acme"

    with RunningTask(tmp_path, "acme") as task:
        episode = started(task)
        carried(episode, 1, steps=1)
        # A writer that does not take the lock, as an older version would not.
        monkeypatch.setattr("limonium.local.saving.held_by_one_writer", lambda directory: open(__file__, "rb"))
        save_task(tmp_path, "acme", list(task.entries()), task.blobs)
        before = sorted(path.name for path in directory.rglob("*"))

        with pytest.raises(StoredTaskError, match="another writer"):
            task.sync()

        assert sorted(path.name for path in directory.rglob("*")) == before


def test_a_task_saved_before_is_written_again_once_nobody_holds_it(tmp_path: Path) -> None:
    with RunningTask(tmp_path, "acme") as task:
        episode = started(task)
        carried(episode, 1, steps=1)
        entries, blobs = list(task.entries()), task.blobs

    assert save_task(tmp_path, "acme", entries, blobs) == 1
    assert save_task(tmp_path, "acme", entries, blobs) == 1
