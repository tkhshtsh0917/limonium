"""Keeping a task in a store of objects is counted: requests by kind, and the bytes that went each way."""

from __future__ import annotations

import pytest
from local_setup import finished
from s3_setup import BUCKET, bucket

from limonium.accounting import CountedObjectStore, StoreCounts
from limonium.local import load_task_from, save_task_to
from limonium.memory import MemoryObjectStore
from limonium.s3 import S3ObjectStore


def test_every_call_to_a_store_is_counted_with_its_bytes() -> None:
    episode, ports = finished(0)
    memory = MemoryObjectStore()
    counted = CountedObjectStore(memory)
    save_task_to(counted, "acme", episode.kernel.entries(), ports.blobs)
    kept = {key: memory.get(key) for key in memory.keys()}
    blobs = sum(key.startswith("blobs/") for key in kept)

    assert (counted.counts.requests["put"], counted.counts.requests["put_new"]) == (blobs + 1, 1)
    assert counted.counts.sent == sum(len(data) for data in kept.values())
    assert counted.counts.received == 0

    # Each blob is first looked for, and was not there.
    assert counted.counts.requests["get"] == blobs

    load_task_from(counted, "acme")

    assert counted.counts.received >= sum(len(data) for data in kept.values())


def test_a_bucket_counts_each_request_it_sends_and_each_page_it_lists(monkeypatch: pytest.MonkeyPatch) -> None:
    counts = StoreCounts()

    with bucket(monkeypatch) as client:
        store = S3ObjectStore(client, BUCKET, counts=counts)
        opened = counts.requests.copy()

        for number in range(1001):
            store.put(f"blobs/{number:04}", b"xy")

        assert len(store.keys("blobs/")) == 1001
        assert store.get("blobs/0000", 1) == b"y"
        assert store.get("blobs/0000", 1, 1) == b""

    assert opened == {"PutObject": 2}
    assert counts.requests == {"PutObject": 1003, "ListObjectsV2": 2, "GetObject": 1, "HeadObject": 1}
    assert (counts.sent, counts.received) == (2002, 1)
