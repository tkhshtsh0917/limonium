"""One writer holds a running task: through a sync, and not after an opening that failed."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from task_setup import run

from limonium.local import RunningTask, StoredTaskError


def test_a_task_is_let_go_of_when_its_opening_fails(tmp_path: Path) -> None:
    run(tmp_path, 1)
    directory = tmp_path / "tasks" / "acme"
    (directory / "log" / f"{99:020}-{99:020}.jsonl").write_bytes(b"")

    with pytest.raises(StoredTaskError) as failed:
        RunningTask(tmp_path, "acme")

    # What the failure holds on to must not hold the task.
    assert failed.traceback
    (directory / "log" / f"{99:020}-{99:020}.jsonl").unlink()
    RunningTask(tmp_path, "acme").close()


def test_the_task_is_held_while_its_open_log_is_away_during_a_sync(tmp_path: Path) -> None:
    run(tmp_path, 1)
    directory = tmp_path / "tasks" / "acme"

    with RunningTask(tmp_path, "acme"):
        os.replace(directory / "open.jsonl", directory / "elsewhere.jsonl")

        with pytest.raises(StoredTaskError, match="another writer"):
            RunningTask(tmp_path, "acme")

    assert not (directory / "open.jsonl").exists()


def test_a_sync_makes_the_names_it_changed_durable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    synced: list[str] = []
    monkeypatch.setattr("limonium.local.openlog.sync_directory", lambda directory: synced.append(directory.name))

    run(tmp_path, 1)

    assert synced == ["log", "acme"]
