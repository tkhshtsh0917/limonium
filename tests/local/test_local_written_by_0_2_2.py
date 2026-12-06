"""Tasks that limonium 0.2.2 wrote are read, continued, synced and taken over: files it wrote, kept as they were."""

from __future__ import annotations

import shutil
from pathlib import Path

from running_setup import carried
from task_setup import went_on

from limonium.local import (
    FORMAT,
    FORMAT_WITHOUT_EPOCH,
    DirectoryObjectStore,
    RunningTask,
    load_task,
    save_task,
    take_over,
    task_names,
)

WRITTEN = Path(__file__).parent.parent / "fixtures" / "written_by_0_2_2"


def _copied(root: str, to: Path) -> Path:
    return Path(shutil.copytree(WRITTEN / root, to / root))


def test_a_task_written_by_0_2_2_is_read_as_it_was_written(tmp_path: Path) -> None:
    root = _copied("ran", tmp_path)
    saved = load_task(root, "acme")

    assert task_names(root) == ["acme"]
    assert (saved.manifest.format, saved.manifest.epoch, saved.manifest.generation) == (FORMAT_WITHOUT_EPOCH, None, 2)
    assert len(saved.entries) == saved.manifest.entries == 17
    assert [segment.key for segment in saved.manifest.segments] == [
        f"log/{1:020}-{11:020}.jsonl",
        f"log/{12:020}-{17:020}.jsonl",
    ]


def test_a_task_written_by_0_2_2_is_run_on_and_keeps_its_segments(tmp_path: Path) -> None:
    root = _copied("ran", tmp_path)
    before = load_task(root, "acme")

    assert save_task(root, "acme", before.entries, before.blobs) == 2

    with RunningTask(root, "acme") as task:
        carried(went_on(task), 1, steps=1)
        assert task.sync() == 3

    after = load_task(root, "acme")

    assert (after.manifest.format, after.manifest.epoch) == (FORMAT, 0)
    assert after.entries[: len(before.entries)] == before.entries
    assert after.manifest.segments[:2] == before.manifest.segments


def test_a_task_written_by_0_2_2_is_taken_over(tmp_path: Path) -> None:
    root = _copied("ran", tmp_path)

    assert take_over(DirectoryObjectStore(root), "acme") == 1

    after = load_task(root, "acme")

    assert (after.manifest.generation, after.manifest.format, after.manifest.epoch) == (3, FORMAT, 1)


def test_a_sync_that_0_2_2_stopped_after_the_rename_is_finished_on_opening(tmp_path: Path) -> None:
    root = _copied("stopped", tmp_path)

    assert load_task(root, "acme").manifest.entries == 11

    with RunningTask(root, "acme") as task:
        assert len(task.entries()) == 18

    after = load_task(root, "acme")

    assert (after.manifest.generation, after.manifest.entries, after.manifest.format) == (2, 18, FORMAT)
