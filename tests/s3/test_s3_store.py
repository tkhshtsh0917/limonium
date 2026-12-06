"""The store in an S3-compatible bucket: opening it checks the condition of a new key, and each dialect is asked its way."""

from __future__ import annotations

import threading
from typing import Any

import pytest
from botocore.exceptions import ClientError
from s3_setup import BUCKET, bucket

from limonium.s3 import PROBE, Dialect, S3ObjectStore, UnsupportedStore


class Careless:
    """A client of a store that ignores the condition of a new key, as some S3-compatible stores do."""

    def __init__(self, client: Any) -> None:
        self._client = client

    def put_object(self, **request: Any) -> Any:
        request.pop("IfNoneMatch", None)
        return self._client.put_object(**request)


class Busy:
    """A client whose conditional writes first meet ``times`` others under way (HTTP 409)."""

    def __init__(self, client: Any, times: int) -> None:
        self._client, self.left = client, times

    def put_object(self, **request: Any) -> Any:
        if self.left:
            self.left -= 1
            raise ClientError({"Error": {"Code": "ConditionalRequestConflict"}}, "PutObject")

        return self._client.put_object(**request)


def test_opening_a_store_that_keeps_the_condition_writes_the_probe_once(monkeypatch: pytest.MonkeyPatch) -> None:
    with bucket(monkeypatch) as client:
        S3ObjectStore(client, BUCKET, prefix="runs/")
        store = S3ObjectStore(client, BUCKET, prefix="runs/")

        assert store.keys() == [PROBE]
        assert client.list_objects_v2(Bucket=BUCKET)["Contents"][0]["Key"] == f"runs/{PROBE}"


def test_a_store_that_ignores_the_condition_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    with bucket(monkeypatch) as client, pytest.raises(UnsupportedStore, match="ignores the condition"):
        S3ObjectStore(Careless(client), BUCKET)


def test_a_conditional_write_that_met_another_is_sent_again(monkeypatch: pytest.MonkeyPatch) -> None:
    with bucket(monkeypatch) as client:
        assert S3ObjectStore(Busy(client, 2), BUCKET, check=False).put_new("tasks/a", b"x")

        with pytest.raises(ClientError, match="ConditionalRequestConflict"):
            S3ObjectStore(Busy(client, 3), BUCKET, check=False).put_new("tasks/b", b"x")

        assert S3ObjectStore(client, BUCKET, check=False).keys() == ["tasks/a"]


def test_the_dialect_of_gcs_asks_for_generation_zero_on_new_keys_only(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[tuple[str, bytes | None]] = []

    def seen(request: Any, **_: Any) -> None:
        # A prepared request holds its headers as bytes.
        sent.append((request.url.rsplit("/", 1)[-1], request.headers.get("x-goog-if-generation-match")))

    with bucket(monkeypatch) as client:
        client.meta.events.register("before-send.s3.PutObject", seen)
        store = S3ObjectStore(client, BUCKET, dialect=Dialect.GCS, check=False)
        store.put_new("tasks/new", b"x")
        store.put("tasks/old", b"x")

    assert sent == [("new", b"0"), ("old", None)]


def test_the_header_of_gcs_stays_off_the_other_writes_of_a_shared_client(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[tuple[str, bytes | None]] = []

    with bucket(monkeypatch) as client:
        plain = S3ObjectStore(client, BUCKET, check=False)
        gcs = [S3ObjectStore(client, BUCKET, dialect=Dialect.GCS, check=False) for _ in range(2)]

        def seen(request: Any, **_: Any) -> None:
            name = request.url.rsplit("/", 1)[-1]
            sent.append((name, request.headers.get("x-goog-if-generation-match")))

            if name == "new":
                # Another thread writes through the same client while the conditional write is sent.
                other = threading.Thread(target=plain.put, args=("tasks/meanwhile", b"x"))
                other.start()
                other.join()

        client.meta.events.register("before-send.s3.PutObject", seen)
        gcs[1].put_new("tasks/new", b"x")
        gcs[0].put("tasks/old", b"x")

    assert sent == [("new", b"0"), ("meanwhile", None), ("old", None)]


@pytest.mark.parametrize("prefix", ["runs", "/runs/", "runs//", "../runs/"])
def test_a_prefix_is_a_key_followed_by_a_slash(monkeypatch: pytest.MonkeyPatch, prefix: str) -> None:
    with bucket(monkeypatch) as client, pytest.raises(ValueError, match="is not a prefix"):
        S3ObjectStore(client, BUCKET, prefix=prefix)


def test_stores_below_two_prefixes_of_one_bucket_keep_apart(monkeypatch: pytest.MonkeyPatch) -> None:
    with bucket(monkeypatch) as client:
        one, two = (S3ObjectStore(client, BUCKET, prefix=prefix, check=False) for prefix in ("one/", "two/"))
        one.put("tasks/a", b"1")
        two.put("tasks/a", b"2")

        assert (one.get("tasks/a"), two.get("tasks/a"), one.keys(), two.keys("tasks/")) == (
            b"1",
            b"2",
            ["tasks/a"],
            ["tasks/a"],
        )
