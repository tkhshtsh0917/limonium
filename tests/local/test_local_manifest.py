"""A manifest whose own digests hold, but which says something else than the task, is not believed."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest
from local_setup import finished

from limonium.local import (
    FORMAT,
    DirectoryBlobStore,
    DirectoryObjectStore,
    Manifest,
    StoredTaskError,
    load_task,
    save_task,
)
from limonium.local.layout import latest_manifest


def _rewritten(root: Path, change: Callable[[Path, Manifest], Manifest]) -> None:
    """Save a task, then write its manifest again as ``change`` makes it."""
    episode, ports = finished(0)
    save_task(root, "acme", episode.kernel.entries(), ports.blobs)
    directory = root / "tasks" / "acme"
    manifest = latest_manifest(DirectoryObjectStore(root), "acme")
    assert manifest is not None
    path = directory / "manifest" / f"{manifest.generation:020}.json"
    path.write_bytes(change(directory, manifest).to_bytes())


def _without_last_line_end(directory: Path, manifest: Manifest) -> Manifest:
    (segment,) = manifest.segments
    path = directory / segment.key
    data = path.read_bytes()[:-1]
    path.write_bytes(data)
    changed = replace(segment, size=len(data), sha256=hashlib.sha256(data).hexdigest())

    return replace(manifest, segments=(changed,))


CHANGES: dict[str, Callable[[Path, Manifest], Manifest]] = {
    "does not end a line": _without_last_line_end,
    "holds": lambda directory, manifest: replace(manifest, entries=manifest.entries + 1),
    "another state": lambda directory, manifest: replace(manifest, state_hash="0" * 64),
    "not the one": lambda directory, manifest: replace(manifest, log_head="0" * 64),
    "does not continue": lambda directory, manifest: replace(
        manifest, segments=(replace(manifest.segments[0], head="0" * 64),)
    ),
    "does not hold entries": lambda directory, manifest: replace(
        manifest, segments=(replace(manifest.segments[0], last=manifest.segments[0].last + 1),)
    ),
}


@pytest.mark.parametrize("message", list(CHANGES))
def test_a_manifest_that_does_not_describe_its_task_is_found(tmp_path: Path, message: str) -> None:
    _rewritten(tmp_path, CHANGES[message])

    with pytest.raises(StoredTaskError, match=message):
        load_task(tmp_path, "acme")


def test_a_manifest_of_another_format_is_not_read(tmp_path: Path) -> None:
    _rewritten(tmp_path, lambda directory, manifest: manifest)
    (path,) = (tmp_path / "tasks" / "acme" / "manifest").iterdir()
    path.write_bytes(path.read_bytes().replace(FORMAT.encode(), b"limonium-task@9"))

    with pytest.raises(StoredTaskError, match="another format"):
        load_task(tmp_path, "acme")


def test_a_path_is_never_read_as_a_blob(tmp_path: Path) -> None:
    elsewhere = tmp_path / "elsewhere.txt"
    elsewhere.write_bytes(b"not a blob")
    store = DirectoryBlobStore(tmp_path / "root")

    assert str(elsewhere) not in store

    with pytest.raises(KeyError):
        store.get(str(elsewhere))


def test_a_blob_that_is_there_is_not_written_again(tmp_path: Path) -> None:
    store = DirectoryBlobStore(tmp_path)
    path = store.path(store.put(b"once"))
    path.chmod(0o444)
    written = path.stat().st_mtime_ns

    store.put(b"once")

    assert path.stat().st_mtime_ns == written
