"""A running task on disk: its log joins what was synced with the open log, and it goes on where it stood."""

from __future__ import annotations

from pathlib import Path

import pytest
from running_setup import carried, lines_of
from task_setup import run, started, went_on

from limonium import SystemClock
from limonium.contract import entry_line
from limonium.gates import WindowDetection
from limonium.local import RunningTask, StoredTaskError, load_task, save_task
from limonium.memory import MemoryLog
from limonium.render import Ledger
from limonium.replay import replay


def test_every_sync_makes_the_open_log_the_next_segment_and_writes_a_generation(tmp_path: Path) -> None:
    assert run(tmp_path, 3) == [1, 2, 3]

    saved = load_task(tmp_path, "acme")
    directory = tmp_path / "tasks" / "acme"
    joined = b"".join((directory / segment.key).read_bytes() for segment in saved.manifest.segments)

    assert joined == b"".join(entry_line(entry) + b"\n" for entry in saved.entries)
    assert len(saved.manifest.segments) == 3
    assert (directory / "open.jsonl").read_bytes() == b""


def test_what_was_recorded_since_the_last_sync_is_kept_and_the_task_goes_on_from_it(tmp_path: Path) -> None:
    run(tmp_path, 1)

    with RunningTask(tmp_path, "acme") as task:
        episode = went_on(task)
        carried(episode, 1, steps=1)
        recorded = list(task.entries())

    with RunningTask(tmp_path, "acme") as task:
        assert list(task.entries()) == recorded
        episode = went_on(task)
        carried(episode, 1)
        task.sync()

    saved = load_task(tmp_path, "acme")
    again = replay(saved.entries, saved.blobs, Ledger(), WindowDetection())

    assert saved.manifest.sealed
    assert [entry.op for entry in again.kernel.entries()] == [entry.op for entry in saved.entries]


def test_a_sync_with_nothing_new_writes_nothing(tmp_path: Path) -> None:
    with RunningTask(tmp_path, "acme") as task:
        assert task.sync() == 0
        started(task)
        assert task.sync() == task.sync() == 1

    assert len(list((tmp_path / "tasks" / "acme" / "manifest").iterdir())) == 1


def test_a_second_writer_is_kept_out_while_the_first_holds_the_task(tmp_path: Path) -> None:
    with RunningTask(tmp_path, "acme"):
        with pytest.raises(StoredTaskError, match="another writer"):
            RunningTask(tmp_path, "acme")

    RunningTask(tmp_path, "acme").close()


def test_a_task_saved_from_memory_is_opened_and_goes_on_over_disk(tmp_path: Path) -> None:
    with RunningTask(tmp_path / "first", "acme") as task:
        episode = started(task)
        carried(episode, 1, steps=2)
        entries, blobs = list(task.entries()), task.blobs

    save_task(tmp_path, "acme", entries, blobs)

    with RunningTask(tmp_path, "acme") as task:
        assert list(task.entries()) == entries
        carried(went_on(task), 1)
        task.sync()

    assert load_task(tmp_path, "acme").manifest.sealed


def test_a_branch_of_a_running_task_is_kept_in_memory(tmp_path: Path) -> None:
    with RunningTask(tmp_path, "acme") as task:
        episode = started(task)
        carried(episode, 1, steps=1)
        task.sync()
        carried(episode, 1, steps=1)
        branch = task.fork()

        assert isinstance(branch, MemoryLog)
        assert list(branch.entries()) == list(task.entries())
        assert isinstance(task.ports().clock, SystemClock)
        assert len(lines_of(tmp_path / "tasks" / "acme" / "open.jsonl")) < len(task.entries())
