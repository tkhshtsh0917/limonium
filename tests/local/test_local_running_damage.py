"""A running log that was cut off is set right when it is opened; one that was damaged otherwise is not opened."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest
from running_setup import carried, lines_of, opened

from limonium.contract import entry_line
from limonium.local import FileLog, StoredTaskError


def _written(path: Path, steps: int = 2) -> list[bytes]:
    with FileLog(path) as log:
        episode, _ = opened(1, log)
        carried(episode, 1, steps=steps)

    return lines_of(path)


@pytest.mark.parametrize("kept", [0, 1, 37])
def test_a_last_line_cut_off_before_its_end_is_removed_from_the_file(tmp_path: Path, kept: int) -> None:
    path = tmp_path / "acme.jsonl"
    lines = _written(path)
    whole = path.read_bytes()
    path.write_bytes(whole[: len(whole) - len(lines[-1]) - 1 + kept])

    with FileLog(path) as log:
        assert [entry_line(entry) for entry in log.entries()] == lines[:-1]

    assert path.read_bytes() == whole[: len(whole) - len(lines[-1]) - 1]


def test_a_log_that_was_cut_off_goes_on_from_its_last_whole_line(tmp_path: Path) -> None:
    path = tmp_path / "acme.jsonl"
    lines = _written(path)
    path.write_bytes(path.read_bytes()[:-5])

    with FileLog(path) as log:
        last = log.entries()[-1]
        log.append(replace(last, seq=last.seq + 1))

    assert len(lines_of(path)) == len(lines)


@pytest.mark.parametrize(
    ("damage", "message"),
    [
        (lambda lines: [*lines[:-1], lines[-1][:-1] + b"!"], "not an entry"),
        (lambda lines: [lines[0], b"{}", *lines[1:]], "not an entry"),
        (lambda lines: [lines[0], *lines[2:]], "from its start"),
        (lambda lines: lines[1:], "from its start"),
        (lambda lines: [lines[1], lines[0], *lines[2:]], "from its start"),
    ],
    ids=["last whole line", "a line in between", "a line missing", "the first missing", "two exchanged"],
)
def test_a_whole_line_that_does_not_read_as_the_log_stops_the_opening(
    tmp_path: Path, damage: Callable[[list[bytes]], list[bytes]], message: str
) -> None:
    path = tmp_path / "acme.jsonl"
    path.write_bytes(b"".join(line + b"\n" for line in damage(_written(path))))
    before = path.read_bytes()

    with pytest.raises(StoredTaskError, match=message):
        FileLog(path)

    assert path.read_bytes() == before


def test_a_log_whose_opening_failed_lets_go_of_its_file(tmp_path: Path) -> None:
    path = tmp_path / "acme.jsonl"
    lines = _written(path)
    path.write_bytes(b"".join(line + b"\n" for line in lines[1:]))

    with pytest.raises(StoredTaskError) as failed:
        FileLog(path)

    # What the failure holds on to must not hold the file.
    assert failed.traceback
    path.write_bytes(b"".join(line + b"\n" for line in lines))
    FileLog(path).close()
