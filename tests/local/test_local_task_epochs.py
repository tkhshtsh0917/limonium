"""A running task opens at the epoch of its latest generation, and stops on an open log of an earlier epoch."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from running_setup import carried
from task_setup import run, went_on

from limonium.local import DirectoryObjectStore, RunningTask, TaskTakenOver, load_task, take_over


def _recorded_after_sync(root: Path) -> int:
    """Run a step after the first sync without syncing it, and return how many entries the task holds."""
    run(root, 1)

    with RunningTask(root, "acme") as task:
        carried(went_on(task), 1, steps=1)
        return len(task.entries())


def test_a_running_task_keeps_the_epoch_it_opened_at_in_its_lock(tmp_path: Path) -> None:
    run(tmp_path, 1)
    lock = tmp_path / "tasks" / "acme" / "writer.lock"

    assert json.loads(lock.read_bytes()) == {"epoch": 0}

    take_over(DirectoryObjectStore(tmp_path), "acme")
    RunningTask(tmp_path, "acme").close()

    assert json.loads(lock.read_bytes()) == {"epoch": 1}


def test_an_open_log_recorded_before_a_take_over_stops_the_opening(tmp_path: Path) -> None:
    recorded = _recorded_after_sync(tmp_path)
    take_over(DirectoryObjectStore(tmp_path), "acme")

    with pytest.raises(TaskTakenOver, match="taken over at epoch 1"):
        RunningTask(tmp_path, "acme")

    # The task is let go of, and its open log is kept as it was.
    open_log = tmp_path / "tasks" / "acme" / "open.jsonl"
    assert len(open_log.read_bytes().splitlines()) == recorded - load_task(tmp_path, "acme").manifest.entries
    open_log.rename(tmp_path / "dropped.jsonl")
    RunningTask(tmp_path, "acme").close()


def test_an_empty_open_log_goes_on_at_the_new_epoch(tmp_path: Path) -> None:
    run(tmp_path, 1)
    take_over(DirectoryObjectStore(tmp_path), "acme")

    with RunningTask(tmp_path, "acme") as task:
        carried(went_on(task), 1, steps=1)
        assert task.sync() == 3

    assert load_task(tmp_path, "acme").manifest.epoch == 1


def test_a_lock_written_before_epochs_were_kept_does_not_stop_the_opening(tmp_path: Path) -> None:
    recorded = _recorded_after_sync(tmp_path)
    (tmp_path / "tasks" / "acme" / "writer.lock").write_bytes(b"")
    take_over(DirectoryObjectStore(tmp_path), "acme")

    with RunningTask(tmp_path, "acme") as task:
        assert len(task.entries()) == recorded
