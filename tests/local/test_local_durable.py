"""Syncing a file: past the drive's cache where the platform can, and with an ordinary sync where it cannot."""

from __future__ import annotations

import fcntl
import os
from pathlib import Path

import pytest

from limonium.local.durable import sync_file

FULL = 51


def _calls(path: Path, monkeypatch: pytest.MonkeyPatch, *, full: bool, refused: bool) -> list[str]:
    """Sync ``path`` with a platform that has a full sync or not, which refuses it or not. Return what was called."""
    called: list[str] = []

    def control(handle: int, command: int) -> int:
        called.append(f"fcntl {command}")
        if refused:
            raise OSError("this file system takes no full sync")
        return 0

    if full:
        monkeypatch.setattr(fcntl, "F_FULLFSYNC", FULL, raising=False)
    else:
        monkeypatch.delattr(fcntl, "F_FULLFSYNC", raising=False)

    monkeypatch.setattr(fcntl, "fcntl", control)
    monkeypatch.setattr(os, "fsync", lambda handle: called.append("fsync"))

    with path.open("wb") as file:
        sync_file(file.fileno())

    return called


@pytest.mark.parametrize(
    ("full", "refused", "expected"),
    [(True, False, [f"fcntl {FULL}"]), (True, True, [f"fcntl {FULL}", "fsync"]), (False, False, ["fsync"])],
    ids=["a full sync", "a full sync refused", "no full sync"],
)
def test_a_file_is_synced_past_the_cache_where_the_platform_can(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, full: bool, refused: bool, expected: list[str]
) -> None:
    assert _calls(tmp_path / "file", monkeypatch, full=full, refused=refused) == expected
