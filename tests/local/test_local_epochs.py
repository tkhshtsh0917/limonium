"""A manifest names the epoch of the writer that wrote it; a manifest of the format before epochs is read as epoch 0."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest
from local_setup import finished, started
from world import drive, scripted

from limonium.local import (
    FORMAT,
    FORMAT_WITHOUT_EPOCH,
    DirectoryObjectStore,
    StoredTaskError,
    load_task,
    read_manifest,
    save_task,
)
from limonium.local.layout import manifest_key


def test_a_new_task_is_written_at_epoch_zero(tmp_path: Path) -> None:
    episode, ports = finished(0)
    save_task(tmp_path, "acme", episode.kernel.entries(), ports.blobs)
    manifest = load_task(tmp_path, "acme").manifest

    assert (manifest.format, manifest.epoch) == (FORMAT, 0)
    assert json.loads(manifest.to_bytes())["epoch"] == 0


def test_a_task_written_before_epochs_is_read_and_continued_at_epoch_zero(tmp_path: Path) -> None:
    episode, ports, remaining = started(1, 2)
    save_task(tmp_path, "acme", episode.kernel.entries(), ports.blobs)
    before = replace(load_task(tmp_path, "acme").manifest, epoch=None)
    DirectoryObjectStore(tmp_path).put(manifest_key("acme", 1), before.to_bytes())

    assert "epoch" not in json.loads(before.to_bytes())
    assert load_task(tmp_path, "acme").manifest.format == FORMAT_WITHOUT_EPOCH

    drive(episode, scripted(remaining))
    save_task(tmp_path, "acme", episode.kernel.entries(), ports.blobs)
    manifest = load_task(tmp_path, "acme").manifest

    assert (manifest.generation, manifest.format, manifest.epoch) == (2, FORMAT, 0)


@pytest.mark.parametrize("epoch", [-1, "1", True, 1.0, None])
def test_an_epoch_that_is_not_a_whole_number_from_zero_is_refused(tmp_path: Path, epoch: object) -> None:
    episode, ports = finished(0)
    save_task(tmp_path, "acme", episode.kernel.entries(), ports.blobs)
    document = json.loads(load_task(tmp_path, "acme").manifest.to_bytes())

    with pytest.raises(StoredTaskError, match="epoch"):
        read_manifest(json.dumps({**document, "epoch": epoch}).encode(), "acme")

    del document["epoch"]

    with pytest.raises(StoredTaskError, match="epoch"):
        read_manifest(json.dumps(document).encode(), "acme")
