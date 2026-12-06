"""A sync that loses to another writer as it commits leaves the open log as it was, or what that writer wrote."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from running_setup import carried
from task_setup import run, went_on

from limonium.contract import Entry
from limonium.local import (
    DirectoryObjectStore,
    Manifest,
    RunningTask,
    StoredTaskError,
    TaskTakenOver,
    generations,
    load_task,
    save_task_to,
    take_over,
)
from limonium.ports import ObjectStore


def _lost(root: Path, first: Callable[[RunningTask], object]) -> list[Entry]:
    """Run a step, and sync it while ``first`` writes before the commit; return the entries recorded."""
    with RunningTask(root, "acme") as task:
        carried(went_on(task), 1, steps=1)
        recorded = list(task.entries())
        commit = generations.commit

        def written_first(store: ObjectStore, name: str, manifest: Manifest) -> int:
            first(task)
            return commit(store, name, manifest)

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr("limonium.local.steps.commit", written_first)

            with pytest.raises(StoredTaskError, match="another writer"):
                task.sync()

        _refused_after_the_loss(root, task, recorded)

    assert not (root / "tasks" / "acme" / "sync.json").exists()

    return recorded


def _refused_after_the_loss(root: Path, task: RunningTask, recorded: list[Entry]) -> None:
    """Check that ``task`` takes nothing more after its lost sync, and that its files stay as they are."""
    files = {path: path.read_bytes() for path in (root / "tasks").rglob("*") if path.is_file()}

    for attempt in (lambda: task.append(recorded[-1]), task.sync, task.discard_opening):
        with pytest.raises(StoredTaskError, match="close the task and open it again"):
            attempt()

    assert {path: path.read_bytes() for path in (root / "tasks").rglob("*") if path.is_file()} == files
    assert list(task.entries()) == recorded


def test_a_sync_that_loses_to_a_take_over_keeps_the_open_log_until_it_is_moved_aside(tmp_path: Path) -> None:
    run(tmp_path, 1)
    kept = load_task(tmp_path, "acme").entries
    recorded = _lost(tmp_path, lambda task: take_over(DirectoryObjectStore(tmp_path), "acme"))
    manifest = load_task(tmp_path, "acme").manifest
    directory = tmp_path / "tasks" / "acme"

    assert (manifest.entries, manifest.generation, manifest.epoch) == (len(kept), 2, 1)

    with pytest.raises(TaskTakenOver, match="recorded at epoch 0"):
        RunningTask(tmp_path, "acme")

    assert len((directory / "open.jsonl").read_bytes().splitlines()) == len(recorded) - len(kept)
    (directory / "open.jsonl").rename(tmp_path / "dropped.jsonl")

    with RunningTask(tmp_path, "acme") as task:
        assert task.entries() == kept


def test_a_sync_that_loses_to_a_writer_of_the_same_segment_leaves_it_to_that_writer(tmp_path: Path) -> None:
    run(tmp_path, 1)

    def saved_first(task: RunningTask) -> None:
        save_task_to(DirectoryObjectStore(tmp_path), "acme", task.entries(), task.blobs)

    recorded = _lost(tmp_path, saved_first)

    assert list(load_task(tmp_path, "acme").entries) == recorded

    with RunningTask(tmp_path, "acme") as task:
        assert list(task.entries()) == recorded


class _Paused(BaseException):
    """A writer that stopped right before it writes its manifest, to go on later."""


def test_a_writer_that_names_the_segment_after_the_loss_finds_it(tmp_path: Path) -> None:
    run(tmp_path, 1)
    held: list[tuple[str, bytes]] = []

    class Deferred(DirectoryObjectStore):
        def put_new(self, key: str, data: bytes) -> bool:
            if "/manifest/" in key:
                held.append((key, data))
                raise _Paused
            return super().put_new(key, data)

    def taken_over_and_saved(task: RunningTask) -> None:
        take_over(DirectoryObjectStore(tmp_path), "acme")

        with pytest.raises(_Paused):
            save_task_to(Deferred(tmp_path), "acme", task.entries(), task.blobs)

    recorded = _lost(tmp_path, taken_over_and_saved)

    # The paused writer commits a generation that names the segment the lost sync had written.
    assert DirectoryObjectStore(tmp_path).put_new(*held[0])
    assert list(load_task(tmp_path, "acme").entries) == recorded


def test_a_task_whose_open_log_cannot_be_opened_again_after_a_sync_keeps_its_entries_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run(tmp_path, 1)

    with RunningTask(tmp_path, "acme") as task:
        carried(went_on(task), 1, steps=1)
        recorded = list(task.entries())
        monkeypatch.setattr("limonium.local.task.FileLog", _refused)

        with pytest.raises(OSError, match="too many open files"):
            task.sync()

        assert list(task.entries()) == recorded

        with pytest.raises(StoredTaskError, match="close the task and open it again"):
            task.append(recorded[-1])

    assert list(load_task(tmp_path, "acme").entries) == recorded


def _refused(*args: object, **kwargs: object) -> RunningTask:
    raise OSError("too many open files")
