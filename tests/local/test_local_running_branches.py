"""A branch of a task whose log is kept in a file: in a file named for it, or in memory."""

from __future__ import annotations

from pathlib import Path

import pytest
from running_setup import carried, lines_of, opened

from limonium.contract import entry_line
from limonium.local import FileLog


def test_a_branch_stays_in_memory_unless_a_file_is_named_for_it(tmp_path: Path) -> None:
    with FileLog(tmp_path / "acme.jsonl") as log:
        episode, _ = opened(1, log)
        carried(episode, 1, steps=2)
        branch = episode.fork()
        carried(branch, 1)

        assert len(log.entries()) < len(branch.kernel.entries())
        assert lines_of(log.path) == [entry_line(entry) for entry in log.entries()]
        assert [path.name for path in tmp_path.iterdir()] == ["acme.jsonl"]


def test_a_branch_goes_to_the_file_named_for_it_and_grows_on_its_own(tmp_path: Path) -> None:
    names = iter(tmp_path / f"branch-{number}.jsonl" for number in range(1, 9))

    with FileLog(tmp_path / "acme.jsonl", lambda: next(names)) as log:
        episode, _ = opened(1, log)
        carried(episode, 1, steps=2)
        branch = episode.fork()
        carried(branch, 1)
        written = lines_of(tmp_path / "branch-1.jsonl")

        assert written == [entry_line(entry) for entry in branch.kernel.entries()]
        assert len(lines_of(log.path)) == len(log.entries()) < len(written)

        carried(branch.fork(), 1, steps=0)
        assert lines_of(tmp_path / "branch-2.jsonl") == written

        (tmp_path / "branch-3.jsonl").touch()

        with pytest.raises(FileExistsError):
            log.fork()
