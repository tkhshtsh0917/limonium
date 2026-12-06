"""A sync that stopped after the open log was renamed is finished when the task is opened again."""

from __future__ import annotations

import hashlib
import os
from dataclasses import replace
from pathlib import Path

import pytest
from running_setup import carried
from task_setup import run, started, went_on

from limonium.local import DirectoryObjectStore, FileLog, RunningTask, StoredTaskError, load_task
from limonium.local.layout import manifest_key, segment_key
from limonium.local.syncmark import SyncMark, write_mark


def _renamed(root: Path, former: bool = False) -> tuple[Path, int]:
    """Run a step after the first sync, then mark and rename the open log as a sync does, and stop there.

    With ``former``, the task is written as before epochs and marks: the sync leaves no mark, and the
    segment is named as before keys named digests.
    """
    run(root, 1)

    with RunningTask(root, "acme") as task:
        carried(went_on(task), 1, steps=1)
        entries = list(task.entries())

    directory = root / "tasks" / "acme"
    first = load_task(root, "acme").manifest.entries + 1
    digest = hashlib.sha256((directory / "open.jsonl").read_bytes()).hexdigest()
    key = f"log/{first:020}-{entries[-1].seq:020}.jsonl" if former else segment_key(first, entries[-1].seq, digest)

    if former:
        before = replace(load_task(root, "acme").manifest, epoch=None)
        DirectoryObjectStore(root).put(manifest_key("acme", 1), before.to_bytes())
    else:
        write_mark(directory, SyncMark(1, key))

    os.replace(directory / "open.jsonl", directory / key)

    return directory, len(entries)


@pytest.mark.parametrize("former", [False, True])
def test_a_sync_that_stopped_after_the_rename_is_finished_on_opening(tmp_path: Path, former: bool) -> None:
    directory, recorded = _renamed(tmp_path, former)

    with RunningTask(tmp_path, "acme") as task:
        assert len(task.entries()) == recorded

    saved = load_task(tmp_path, "acme")

    assert (saved.manifest.generation, saved.manifest.entries) == (2, recorded)
    assert (directory / "open.jsonl").read_bytes() == b""
    assert not (directory / "sync.json").exists()


@pytest.mark.parametrize("damage", ["segment gone", "not the next", "lines out of order", "first line missing"])
def test_files_that_do_not_show_where_a_sync_stopped_stop_the_opening(tmp_path: Path, damage: str) -> None:
    directory, _ = _renamed(tmp_path)
    # Segments are named by the entries they hold, so the one the open log became sorts last.
    orphan = sorted((directory / "log").iterdir())[-1]

    if damage == "segment gone":
        orphan.rename(directory / "elsewhere.jsonl")
    elif damage == "not the next":
        renamed = directory / "log" / f"{99:020}-{99:020}.{'0' * 16}.jsonl"
        orphan.rename(renamed)
        write_mark(directory, SyncMark(1, f"log/{renamed.name}"))
    else:
        lines = orphan.read_bytes().split(b"\n")[:-1]
        kept = [lines[1], lines[0], *lines[2:]] if damage == "lines out of order" else lines[1:]
        orphan.write_bytes(b"\n".join(kept) + b"\n")

    manifests = sorted((directory / "manifest").iterdir())

    with pytest.raises(StoredTaskError) as failed:
        RunningTask(tmp_path, "acme")

    # Nothing is written on the way, the mark stays, and what the failure holds on to does not hold the task.
    assert sorted((directory / "manifest").iterdir()) == manifests
    assert (directory / "sync.json").exists()
    assert failed.traceback
    (directory / "sync.json").unlink()
    (directory / "open.jsonl").unlink(missing_ok=True)
    RunningTask(tmp_path, "acme").close()


def test_a_mark_whose_open_log_is_still_there_names_an_older_segment_and_is_removed(tmp_path: Path) -> None:
    directory, _ = _renamed(tmp_path)
    older = sorted((directory / "log").iterdir())[-1]
    # The open log is there again, as a sync that stopped before its rename leaves it.
    (directory / "open.jsonl").write_bytes(b"")

    with RunningTask(tmp_path, "acme") as task:
        assert len(task.entries()) == load_task(tmp_path, "acme").manifest.entries

    assert older.exists()
    assert not (directory / "sync.json").exists()


def test_an_open_log_from_a_later_entry_takes_only_what_follows_and_is_not_forked(tmp_path: Path) -> None:
    with RunningTask(tmp_path / "first", "acme") as task:
        episode = started(task)
        carried(episode, 1, steps=1)
        entries = list(task.entries())

    with FileLog(tmp_path / "later.jsonl", first=4) as log:
        log.append(entries[3])

        with pytest.raises(ValueError, match="does not follow entry 4"):
            log.append(entries[3])

        with pytest.raises(ValueError, match="from entry 4 on"):
            log.fork()

    with pytest.raises(StoredTaskError, match="from entry 5"):
        FileLog(tmp_path / "later.jsonl", first=5)
