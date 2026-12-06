"""Segments that no manifest names are finished only as the mark of a sync names them, and never stop a task."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest
from local_setup import started
from running_setup import carried
from task_setup import run, went_on
from world import scripted

from limonium.local import (
    DirectoryObjectStore,
    RunningTask,
    StoredTaskError,
    TaskTakenOver,
    load_task,
    save_task_to,
    take_over,
)
from limonium.local.layout import segment_key
from limonium.local.syncmark import SyncMark, write_mark


class _TakenOverOnSegment(DirectoryObjectStore):
    """A store in which another writer takes the task over right after the first segment is written."""

    def __init__(self, root: Path) -> None:
        super().__init__(root)
        self._other, self._taken = DirectoryObjectStore(root), False

    def put(self, key: str, data: bytes) -> None:
        super().put(key, data)

        if "/log/" in key and not self._taken:
            self._taken = True
            take_over(self._other, "acme")


class _Stopped(Exception):
    """The process of a writer ended."""


class _StoppedBeforeManifest(DirectoryObjectStore):
    """A store in which every writer stops before it writes a manifest, as if its process ended there."""

    def put_new(self, key: str, data: bytes) -> bool:
        if "/manifest/" in key:
            raise _Stopped
        return super().put_new(key, data)


def _opened(root: Path) -> tuple[int, int, int | None]:
    with RunningTask(root, "acme") as task:
        recorded = len(task.entries())

    manifest = load_task(root, "acme").manifest

    return recorded, manifest.generation, manifest.epoch


def test_the_segment_of_a_writer_that_was_taken_over_is_not_taken_in(tmp_path: Path) -> None:
    episode, ports, rest = started(1, 1)
    save_task_to(DirectoryObjectStore(tmp_path), "acme", episode.kernel.entries(), ports.blobs, epoch=0)
    kept = len(episode.kernel.entries())
    episode.step(scripted(rest)(episode.context()))

    with pytest.raises(TaskTakenOver):
        save_task_to(_TakenOverOnSegment(tmp_path), "acme", episode.kernel.entries(), ports.blobs, epoch=0)

    assert len(list((tmp_path / "tasks" / "acme" / "log").iterdir())) == 2
    assert _opened(tmp_path) == (kept, 2, 1)


def test_a_segment_left_by_a_save_that_stopped_does_not_stop_a_running_task(tmp_path: Path) -> None:
    episode, ports, rest = started(1, 1)

    with pytest.raises(_Stopped):
        save_task_to(_StoppedBeforeManifest(tmp_path), "acme", episode.kernel.entries(), ports.blobs)

    episode.step(scripted(rest)(episode.context()))
    save_task_to(DirectoryObjectStore(tmp_path), "acme", episode.kernel.entries(), ports.blobs)

    assert _opened(tmp_path) == (len(episode.kernel.entries()), 1, 0)


def test_a_sync_after_which_another_writer_took_the_task_over_is_not_finished(tmp_path: Path) -> None:
    run(tmp_path, 1)
    directory = tmp_path / "tasks" / "acme"

    with RunningTask(tmp_path, "acme") as task:
        carried(went_on(task), 1, steps=1)
        entries = list(task.entries())

    first = load_task(tmp_path, "acme").manifest.entries + 1
    digest = hashlib.sha256((directory / "open.jsonl").read_bytes()).hexdigest()
    key = segment_key(first, entries[-1].seq, digest)
    write_mark(directory, SyncMark(1, key))
    os.replace(directory / "open.jsonl", directory / key)
    take_over(DirectoryObjectStore(tmp_path), "acme")

    assert _opened(tmp_path) == (first - 1, 2, 1)
    assert not (directory / "sync.json").exists()


def test_a_mark_left_before_the_rename_is_removed_and_the_open_log_kept(tmp_path: Path) -> None:
    run(tmp_path, 1)
    directory = tmp_path / "tasks" / "acme"

    with RunningTask(tmp_path, "acme") as task:
        carried(went_on(task), 1, steps=1)
        recorded = len(task.entries())

    write_mark(directory, SyncMark(1, segment_key(99, 99, "0" * 64)))

    assert _opened(tmp_path) == (recorded, 1, 0)
    assert not (directory / "sync.json").exists()


def test_a_running_task_taken_over_fails_its_sync_and_writes_nothing(tmp_path: Path) -> None:
    run(tmp_path, 1)
    kept = len(load_task(tmp_path, "acme").entries)

    with RunningTask(tmp_path, "acme") as task:
        carried(went_on(task), 1, steps=1)
        take_over(DirectoryObjectStore(tmp_path), "acme")

        with pytest.raises(StoredTaskError, match="another writer"):
            task.sync()

    manifest = load_task(tmp_path, "acme").manifest

    assert (manifest.entries, manifest.generation, manifest.epoch) == (kept, 2, 1)
    assert not (tmp_path / "tasks" / "acme" / "sync.json").exists()


def test_a_mark_that_does_not_read_as_one_stops_the_opening(tmp_path: Path) -> None:
    run(tmp_path, 1)
    (tmp_path / "tasks" / "acme" / "sync.json").write_bytes(b'{"format": "limonium-sync@1"}')

    with pytest.raises(StoredTaskError, match="not a mark"):
        RunningTask(tmp_path, "acme")
