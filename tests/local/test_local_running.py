"""A running log kept in a file: every entry is on disk as it is recorded, and the task resumes from the file."""

from __future__ import annotations

from pathlib import Path

import pytest
from running_setup import carried, lines_of, opened

from limonium import Kernel, ManualClock, Ports
from limonium.contract import entry_line, state_hash
from limonium.local import FileLog, StoredTaskError, load_task, save_task


def test_every_entry_is_in_the_file_as_its_line_once_it_is_recorded(tmp_path: Path) -> None:
    path = tmp_path / "acme.jsonl"

    with FileLog(path) as log:
        episode, _ = opened(1, log)
        carried(episode, 1, steps=2)
        entries = episode.kernel.entries()

        assert lines_of(path) == [entry_line(entry) for entry in entries]
        assert log.path == path


def test_a_task_resumes_from_its_file_where_it_stood_and_goes_on_to_the_same_end(tmp_path: Path) -> None:
    path = tmp_path / "acme.jsonl"

    with FileLog(path) as log:
        episode, ports = opened(1, log)
        carried(episode, 1, steps=2)
        standing = state_hash(episode.kernel.state)

    with FileLog(path) as again:
        kernel = Kernel.resume(Ports(log=again, blobs=ports.blobs, clock=ManualClock()))

        assert state_hash(kernel.state) == standing
        assert list(again.entries()) == list(episode.kernel.entries())

    with FileLog(tmp_path / "whole.jsonl") as log:
        whole, _ = opened(1, log)
        carried(whole, 1)

    assert whole.done and len(whole.kernel.entries()) > len(episode.kernel.entries())


def test_the_file_of_a_running_log_holds_what_a_saved_segment_holds(tmp_path: Path) -> None:
    path = tmp_path / "acme.jsonl"

    with FileLog(path) as log:
        episode, ports = opened(0, log)
        carried(episode, 0)

    save_task(tmp_path / "root", "acme", episode.kernel.entries(), ports.blobs)
    (segment,) = load_task(tmp_path / "root", "acme").manifest.segments

    assert (tmp_path / "root" / "tasks" / "acme" / segment.key).read_bytes() == path.read_bytes()


def test_a_second_writer_is_kept_out_while_the_first_keeps_the_file(tmp_path: Path) -> None:
    path = tmp_path / "acme.jsonl"

    with FileLog(path):
        with pytest.raises(StoredTaskError, match="another writer"):
            FileLog(path)

    FileLog(path).close()


def test_an_entry_out_of_its_place_is_not_written(tmp_path: Path) -> None:
    path = tmp_path / "acme.jsonl"
    episode, _ = opened(0, FileLog(tmp_path / "first.jsonl"))
    first, second = episode.kernel.entries()[:2]

    with FileLog(path) as log:
        with pytest.raises(ValueError, match="does not follow"):
            log.append(second)

        log.append(first)

        with pytest.raises(ValueError, match="does not follow"):
            log.append(first)

    assert lines_of(path) == [entry_line(first)]
