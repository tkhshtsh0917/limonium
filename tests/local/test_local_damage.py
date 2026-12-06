"""A task on disk that does not agree with itself is not read back, and what was written is never changed."""

from __future__ import annotations

from pathlib import Path

import pytest
from local_setup import finished, started
from world import scripted

from limonium.local import DirectoryObjectStore, StoredTaskError, load_task, save_task, save_task_to
from limonium.local.layout import manifest_key


def _saved(root: Path) -> Path:
    episode, ports = finished(0)
    save_task(root, "acme", episode.kernel.entries(), ports.blobs)

    return root / "tasks" / "acme"


def _flip_last_byte(path: Path) -> None:
    data = bytearray(path.read_bytes())
    data[-2] ^= 1
    path.write_bytes(bytes(data))


def test_a_damaged_segment_is_found(tmp_path: Path) -> None:
    (segment,) = (_saved(tmp_path) / "log").iterdir()
    _flip_last_byte(segment)

    with pytest.raises(StoredTaskError, match="damaged"):
        load_task(tmp_path, "acme")


def test_a_missing_segment_is_found(tmp_path: Path) -> None:
    (segment,) = (_saved(tmp_path) / "log").iterdir()
    segment.unlink()

    with pytest.raises(StoredTaskError, match="missing"):
        load_task(tmp_path, "acme")


def test_a_missing_or_changed_blob_is_found(tmp_path: Path) -> None:
    _saved(tmp_path)
    first, second, *_ = sorted(path for path in (tmp_path / "blobs").rglob("*") if path.is_file())
    first.unlink()
    _flip_last_byte(second)

    with pytest.raises(StoredTaskError, match="blob"):
        load_task(tmp_path, "acme")


def test_another_log_is_not_written_over_a_task(tmp_path: Path) -> None:
    _saved(tmp_path)
    other, ports = finished(2)

    with pytest.raises(StoredTaskError, match="not the start"):
        save_task(tmp_path, "acme", other.kernel.entries(), ports.blobs)


class _WrittenFirst(DirectoryObjectStore):
    """A directory store in which another writer writes the next generation once a save wrote its segment."""

    def put(self, key: str, data: bytes) -> None:
        super().put(key, data)

        if "/log/" in key:
            super().put_new(manifest_key("run", 2), b"{}")


def test_a_generation_that_another_writer_wrote_first_is_not_overwritten(tmp_path: Path) -> None:
    episode, ports, rest = started(1, 1)
    save_task(tmp_path, "run", episode.kernel.entries(), ports.blobs)
    directory = tmp_path / "tasks" / "run"
    episode.step(scripted(rest)(episode.context()))

    with pytest.raises(StoredTaskError, match="another writer"):
        save_task_to(_WrittenFirst(tmp_path), "run", episode.kernel.entries(), ports.blobs)

    assert (directory / "manifest" / f"{2:020}.json").read_bytes() == b"{}"


@pytest.mark.parametrize("name", ["", ".hidden", "a/b", "../up", "x" * 201, "名前"])
def test_a_task_is_not_kept_under_a_name_that_is_not_a_plain_file_name(tmp_path: Path, name: str) -> None:
    episode, ports = finished(0)

    with pytest.raises(StoredTaskError, match="name"):
        save_task(tmp_path, name, episode.kernel.entries(), ports.blobs)


def test_nothing_is_read_where_no_task_or_no_such_generation_was_written(tmp_path: Path) -> None:
    with pytest.raises(StoredTaskError, match="no task"):
        load_task(tmp_path, "acme")

    _saved(tmp_path)

    with pytest.raises(StoredTaskError, match="no generation 2"):
        load_task(tmp_path, "acme", generation=2)
