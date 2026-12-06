"""The stores of objects in memory, in a local directory and in an S3-compatible bucket keep the same promises."""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from s3_setup import BUCKET, bucket

from limonium import MemoryObjectStore, ObjectNotFound, ObjectStore
from limonium.local import DirectoryObjectStore
from limonium.ports import MAX_KEY, object_key
from limonium.s3 import S3ObjectStore

Make = Callable[[Path], ObjectStore]
STORES: dict[str, Make] = {"memory": lambda _: MemoryObjectStore(), "directory": DirectoryObjectStore}


@pytest.fixture(params=[*sorted(STORES), "s3"])
def store(request: pytest.FixtureRequest, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[ObjectStore]:
    if request.param != "s3":
        yield STORES[request.param](tmp_path)
        return

    with bucket(monkeypatch) as client:
        yield S3ObjectStore(client, BUCKET, check=False)


def test_a_new_key_is_written_once_and_kept(store: ObjectStore) -> None:
    assert store.put_new("tasks/a/manifest/1.json", b"first")
    assert not store.put_new("tasks/a/manifest/1.json", b"second")

    assert store.get("tasks/a/manifest/1.json") == b"first"


@pytest.mark.parametrize("data", [b"", b"x", b"the same bytes, written twice"])
def test_a_new_key_is_written_once_whatever_bytes_come_again(store: ObjectStore, data: bytes) -> None:
    assert store.put_new("tasks/a/manifest/1.json", data)
    assert not store.put_new("tasks/a/manifest/1.json", data)


def test_put_replaces_and_get_reads_a_range(store: ObjectStore) -> None:
    store.put("blobs/ab/cd/x", b"old")
    store.put("blobs/ab/cd/x", b"0123456789")

    assert store.get("blobs/ab/cd/x", 2, 5) == b"234"
    assert store.get("blobs/ab/cd/x", 8) == b"89"
    assert store.get("blobs/ab/cd/x", 8, 100) == b"89"
    assert store.get("blobs/ab/cd/x", 20) == b""

    with pytest.raises(ValueError, match="not a range"):
        store.get("blobs/ab/cd/x", 5, 2)


def test_a_missing_key_is_not_found(store: ObjectStore) -> None:
    with pytest.raises(ObjectNotFound):
        store.get("tasks/missing")

    store.put("tasks/a/log/1", b"x")

    with pytest.raises(ObjectNotFound):
        store.get("tasks/a")


def test_keys_are_listed_in_order_by_their_prefix(store: ObjectStore) -> None:
    for key in ("tasks/b/manifest/2", "tasks/a/manifest/1", "tasks/ab/log/1", "blobs/aa/bb/c"):
        store.put(key, b"")

    assert store.keys("tasks/a") == ["tasks/a/manifest/1", "tasks/ab/log/1"]
    assert store.keys("tasks/a/") == ["tasks/a/manifest/1"]
    assert store.keys() == ["blobs/aa/bb/c", "tasks/a/manifest/1", "tasks/ab/log/1", "tasks/b/manifest/2"]
    assert store.keys("tasks/a/manifest/1") == ["tasks/a/manifest/1"]
    assert store.keys("tasks/c/") == store.keys("../tasks/") == store.keys("tasks/a/manifest/1/") == []


@pytest.mark.parametrize(
    "key", ["", "/a", "a/", "a//b", "a/../b", ".hidden", "a/.b", "a b", "a\\b", "é", "a" * (MAX_KEY + 1)]
)
def test_a_key_that_breaks_the_rule_is_refused(store: ObjectStore, key: str) -> None:
    with pytest.raises(ValueError, match="not a key"):
        store.put(key, b"")

    with pytest.raises(ValueError, match="not a key"):
        object_key(key)


@pytest.mark.parametrize("same", [False, True])
def test_of_writers_that_race_for_a_new_key_exactly_one_wins(store: ObjectStore, same: bool) -> None:
    if isinstance(store, S3ObjectStore):
        pytest.skip("moto does not promise that racing conditional writes are atomic: checked by hand on a real store")

    key, winners, shared = "tasks/a/manifest/00000000000000000002.json", list[int](), b"one object for all"
    start = threading.Barrier(8)

    def write(number: int) -> None:
        start.wait()

        if store.put_new(key, shared if same else str(number).encode()):
            winners.append(number)

    threads = [threading.Thread(target=write, args=(number,)) for number in range(8)]

    for thread in threads:
        thread.start()

    for thread in threads:
        thread.join()

    assert len(winners) == 1
    assert store.get(key) == (shared if same else str(winners[0]).encode())


def test_a_directory_store_skips_writes_not_yet_in_place(tmp_path: Path) -> None:
    store = DirectoryObjectStore(tmp_path)
    store.put("tasks/a/log/1", b"x")
    (tmp_path / "tasks" / "a" / "log" / ".1.tmp").write_bytes(b"half")

    assert store.keys() == ["tasks/a/log/1"]
