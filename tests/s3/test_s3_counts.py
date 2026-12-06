"""A bucket counts the requests it sends: every write, and every read and page of a listing that was answered."""

from __future__ import annotations

import pytest
from botocore.exceptions import ClientError
from s3_setup import BUCKET, bucket

from limonium import ObjectNotFound
from limonium.accounting import StoreCounts
from limonium.s3 import S3ObjectStore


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


def test_a_bucket_counts_a_write_that_failed(monkeypatch: pytest.MonkeyPatch) -> None:
    with bucket(monkeypatch) as client:
        store = S3ObjectStore(client, "no-such-bucket", check=False)

        with pytest.raises(ClientError):
            store.put("tasks/a", b"abc")

    assert (store.counts.requests["PutObject"], store.counts.sent) == (1, 3)


def test_a_bucket_counts_the_reads_and_listings_answered_with_an_error(monkeypatch: pytest.MonkeyPatch) -> None:
    with bucket(monkeypatch) as client:
        store = S3ObjectStore(client, "no-such-bucket", check=False)

        with pytest.raises(ClientError):
            store.keys()

        found = S3ObjectStore(client, BUCKET, check=False)

        with pytest.raises(ObjectNotFound):
            found.get("tasks/missing", 0, 0)

    assert store.counts.requests == {"ListObjectsV2": 1}
    assert found.counts.requests == {"HeadObject": 1}
