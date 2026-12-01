"""Writing to a running log: a line is synced before it is acknowledged, and taken back when it cannot be."""

from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path

import pytest
from running_setup import carried, lines_of, opened

from limonium.local import FileLog


def _written(path: Path, steps: int = 2) -> list[bytes]:
    with FileLog(path) as log:
        episode, _ = opened(1, log)
        carried(episode, 1, steps=steps)

    return lines_of(path)


def test_a_line_that_cannot_be_synced_is_taken_back(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "acme.jsonl"
    lines = _written(path, steps=1)

    with FileLog(path) as log:
        last = log.entries()[-1]
        log.append(replace(last, seq=len(lines) + 1))
        lines = lines_of(path)
        last = replace(last, seq=len(lines) + 1)

        def failing(handle: int) -> None:
            raise OSError("the disk is full")

        monkeypatch.setattr("limonium.local.running.sync_file", failing)

        with pytest.raises(OSError, match="disk is full"):
            log.append(last)

        monkeypatch.undo()

        assert len(log.entries()) == len(lines)
        assert lines_of(path) == lines

        log.append(last)

    assert len(lines_of(path)) == len(lines) + 1


def test_a_new_file_is_made_in_a_directory_that_did_not_exist(tmp_path: Path) -> None:
    path = tmp_path / "a" / "b" / "acme.jsonl"

    with FileLog(path) as log:
        assert log.entries() == ()

    assert path.read_bytes() == b""


def test_every_line_is_synced_before_it_is_acknowledged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "acme.jsonl"
    lines = _written(path, steps=1)
    synced: list[int] = []
    sync = os.fsync

    def counting(handle: int) -> None:
        synced.append(handle)
        sync(handle)

    with FileLog(path) as log:
        monkeypatch.setattr(os, "fsync", counting)
        log.append(replace(log.entries()[-1], seq=len(lines) + 1))
        log.append(replace(log.entries()[-1], seq=len(lines) + 2))

    assert len(synced) == 2
