"""A task kept on one machine, copied to a shared store, and gone on with on another machine that takes it over."""

from __future__ import annotations

from pathlib import Path

import pytest
from resume_setup import drive, resumed, stopped_at

from limonium import ManualClock, MemoryLog, Ports
from limonium.local import (
    DirectoryObjectStore,
    TaskTakenOver,
    load_task,
    load_task_from,
    save_task,
    save_task_to,
    take_over,
)
from limonium.memory import MemoryObjectStore
from limonium.ports import ObjectStore


def _copied(source: ObjectStore, target: ObjectStore) -> None:
    """Copy every object of ``source`` that ``target`` lacks, as a sync to a bucket would."""
    for key in source.keys():
        if not key.endswith("writer.lock"):
            target.put_new(key, source.get(key))


def test_another_machine_goes_on_with_a_task_and_the_first_one_stops(tmp_path: Path) -> None:
    entries, ports = stopped_at(12)
    save_task(tmp_path / "first", "acme", entries, ports.blobs)
    bucket = MemoryObjectStore()
    _copied(DirectoryObjectStore(tmp_path / "first"), bucket)

    saved = load_task_from(bucket, "acme")
    epoch = take_over(bucket, "acme")
    episode = resumed(saved.entries, Ports(log=MemoryLog(), blobs=saved.blobs, clock=ManualClock()))
    drive(episode)
    save_task_to(bucket, "acme", episode.kernel.entries(), saved.blobs, epoch=epoch)

    went_on = load_task_from(bucket, "acme")

    assert went_on.entries == tuple(episode.kernel.entries())
    assert len(went_on.entries) > len(entries) == 12
    assert went_on.entries[: len(entries)] == tuple(entries)
    assert (went_on.manifest.epoch, went_on.manifest.sealed) == (1, True)

    with pytest.raises(TaskTakenOver):
        save_task_to(bucket, "acme", entries, ports.blobs, epoch=0)


def test_a_task_brought_back_from_the_store_is_read_on_disk_as_it_was_written(tmp_path: Path) -> None:
    entries, ports = stopped_at(12)
    bucket = MemoryObjectStore()
    save_task_to(bucket, "acme", entries, ports.blobs)
    take_over(bucket, "acme")
    _copied(bucket, DirectoryObjectStore(tmp_path))

    on_disk, in_store = load_task(tmp_path, "acme"), load_task_from(bucket, "acme")

    assert (on_disk.entries, on_disk.manifest) == (in_store.entries, in_store.manifest)
