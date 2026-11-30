"""Blobs in a directory: named by the digest of their content, and kept once."""

from __future__ import annotations

from pathlib import Path

import pytest

from limonium import BlobNotFound
from limonium.contract import blob_id
from limonium.local import DirectoryBlobStore


def test_a_blob_comes_back_as_it_was_stored(tmp_path: Path) -> None:
    store = DirectoryBlobStore(tmp_path)
    blob = store.put(b"Acme Robotics")

    assert blob == blob_id(b"Acme Robotics")
    assert store.get(blob) == b"Acme Robotics"
    assert blob in store


def test_a_blob_lies_in_two_levels_of_directories_named_by_its_digest(tmp_path: Path) -> None:
    blob = DirectoryBlobStore(tmp_path).put(b"x")

    assert (tmp_path / "blobs" / blob[:2] / blob[2:4] / blob).read_bytes() == b"x"
    assert [path.name for path in (tmp_path / "blobs").rglob("*") if path.is_file()] == [blob]


def test_the_same_content_is_kept_once_and_another_store_on_the_root_sees_it(tmp_path: Path) -> None:
    first, second = DirectoryBlobStore(tmp_path), DirectoryBlobStore(tmp_path)

    assert first.put(b"same") == second.put(b"same")
    assert len([path for path in tmp_path.rglob("*") if path.is_file()]) == 1


@pytest.mark.parametrize("blob", [blob_id(b"never stored"), "../tasks", "not a digest", "A" * 64])
def test_a_blob_that_is_not_there_is_not_found(tmp_path: Path, blob: str) -> None:
    store = DirectoryBlobStore(tmp_path)

    assert blob not in store

    with pytest.raises(BlobNotFound):
        store.get(blob)


def test_writing_leaves_no_file_aside(tmp_path: Path) -> None:
    store = DirectoryBlobStore(tmp_path)

    for text in (b"one", b"two", b"one"):
        store.put(text)

    assert not [path for path in tmp_path.rglob(".*") if path.is_file()]
