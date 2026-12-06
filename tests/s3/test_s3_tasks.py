"""Tasks kept in an S3-compatible bucket: the same keys and bytes as anywhere, handed over, and tagged."""

from __future__ import annotations

import pytest
from local_setup import finished, started
from s3_setup import BUCKET, bucket
from world import scripted

from limonium.local import (
    TaskTakenOver,
    load_tagged,
    load_task_from,
    save_task_to,
    tag_task,
    take_over,
    task_names_in,
)
from limonium.memory import MemoryObjectStore
from limonium.s3 import PROBE, S3ObjectStore


def test_a_task_in_a_bucket_is_kept_in_the_bytes_it_is_kept_in_memory(monkeypatch: pytest.MonkeyPatch) -> None:
    episode, ports = finished(0)
    memory = MemoryObjectStore()
    save_task_to(memory, "acme", episode.kernel.entries(), ports.blobs)

    with bucket(monkeypatch) as client:
        store = S3ObjectStore(client, BUCKET, prefix="runs/")
        save_task_to(store, "acme", episode.kernel.entries(), ports.blobs)

        assert {key: store.get(key) for key in store.keys() if key != PROBE} == {
            key: memory.get(key) for key in memory.keys()
        }
        assert load_task_from(store, "acme").entries == tuple(episode.kernel.entries())
        assert task_names_in(store) == ["acme"]


def test_a_task_in_a_bucket_is_handed_over_and_tagged(monkeypatch: pytest.MonkeyPatch) -> None:
    episode, ports, rest = started(1, 1)

    with bucket(monkeypatch) as client:
        store = S3ObjectStore(client, BUCKET)
        save_task_to(store, "acme", episode.kernel.entries(), ports.blobs, epoch=0)
        tag_task(store, "start", "acme")
        epoch = take_over(store, "acme")
        episode.step(scripted(rest)(episode.context()))

        with pytest.raises(TaskTakenOver):
            save_task_to(store, "acme", episode.kernel.entries(), ports.blobs, epoch=0)

        assert save_task_to(store, "acme", episode.kernel.entries(), ports.blobs, epoch=epoch) == 3
        assert len(load_tagged(store, "start").entries) < len(load_task_from(store, "acme").entries)
