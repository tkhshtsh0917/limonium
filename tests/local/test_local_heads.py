"""A task on disk names the head of its log, after every segment and at its end; the former format is still read."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from local_setup import finished, started
from world import drive, scripted

from limonium.contract import log_head
from limonium.local import FORMAT, FORMER_FORMAT, Manifest, StoredTaskError, load_task, read_manifest, save_task
from limonium.local.layout import latest_manifest, manifest_path
from limonium.local.lines import log_digest


def _in_two_generations(root: Path) -> tuple[Manifest, int]:
    """Save a task after two steps and again at its end. Return its manifest and where the first segment ends."""
    episode, ports, remaining = started(1, 2)
    save_task(root, "acme", episode.kernel.entries(), ports.blobs)
    first = len(episode.kernel.entries())

    drive(episode, scripted(remaining))
    save_task(root, "acme", episode.kernel.entries(), ports.blobs)

    return load_task(root, "acme").manifest, first


def _as_former(root: Path, generation: int) -> None:
    """Write generation ``generation`` again as the former format had it: the digest of the bytes, and no heads."""
    directory = root / "tasks" / "acme"
    entries = load_task(root, "acme", generation).entries
    manifest = load_task(root, "acme", generation).manifest
    former = replace(
        manifest,
        log_head=None,
        log_sha256=log_digest(entries),
        segments=tuple(replace(segment, head=None) for segment in manifest.segments),
    )

    manifest_path(directory, generation).write_bytes(former.to_bytes())


def test_a_manifest_names_the_head_of_the_log_after_every_segment_and_at_its_end(tmp_path: Path) -> None:
    manifest, first = _in_two_generations(tmp_path)
    entries = load_task(tmp_path, "acme").entries

    assert manifest.format == FORMAT
    assert [segment.head for segment in manifest.segments] == [log_head(entries[:first]), log_head(entries)]
    assert manifest.log_head == log_head(entries)
    assert manifest.log_sha256 is None and b"log_sha256" not in manifest.to_bytes()


def test_a_segment_put_in_the_place_of_another_is_found_where_it_stands(tmp_path: Path) -> None:
    manifest, _ = _in_two_generations(tmp_path)
    directory = tmp_path / "tasks" / "acme"
    first, second = manifest.segments
    exchanged = replace(manifest, segments=(replace(first, head=second.head), second))

    manifest_path(directory, manifest.generation).write_bytes(exchanged.to_bytes())

    with pytest.raises(StoredTaskError, match=f"{first.key} does not continue"):
        load_task(tmp_path, "acme")


def test_a_task_written_in_the_former_format_is_read_and_checked_by_its_bytes(tmp_path: Path) -> None:
    episode, ports = finished(0)
    save_task(tmp_path, "acme", episode.kernel.entries(), ports.blobs)
    _as_former(tmp_path, 1)
    task = load_task(tmp_path, "acme")

    assert task.manifest.format == FORMER_FORMAT
    assert (task.manifest.log_head, task.manifest.segments[0].head) == (None, None)
    assert list(task.entries) == list(episode.kernel.entries())

    directory = tmp_path / "tasks" / "acme"
    manifest_path(directory, 1).write_bytes(replace(task.manifest, log_sha256="0" * 64).to_bytes())

    with pytest.raises(StoredTaskError, match="not the one"):
        load_task(tmp_path, "acme")


def test_a_task_of_the_former_format_is_continued_in_this_one_with_every_head(tmp_path: Path) -> None:
    episode, ports, remaining = started(1, 2)
    save_task(tmp_path, "acme", episode.kernel.entries(), ports.blobs)
    _as_former(tmp_path, 1)
    first = len(episode.kernel.entries())

    drive(episode, scripted(remaining))
    entries = episode.kernel.entries()

    assert save_task(tmp_path, "acme", entries, ports.blobs) == 2
    assert load_task(tmp_path, "acme", 1).manifest.format == FORMER_FORMAT

    manifest = load_task(tmp_path, "acme").manifest

    assert manifest.format == FORMAT
    assert [segment.head for segment in manifest.segments] == [log_head(entries[:first]), log_head(entries)]


def test_a_task_of_the_former_format_is_not_continued_by_another_log(tmp_path: Path) -> None:
    episode, ports = finished(0)
    save_task(tmp_path, "acme", episode.kernel.entries(), ports.blobs)
    _as_former(tmp_path, 1)
    other, other_ports = finished(1)

    with pytest.raises(StoredTaskError, match="not the start"):
        save_task(tmp_path, "acme", other.kernel.entries(), other_ports.blobs)


@pytest.mark.parametrize(
    "change", ["no head of the log", "no head of a segment", "a head that is no digest", "a head too many"]
)
def test_a_manifest_whose_heads_do_not_go_with_its_format_is_not_read(tmp_path: Path, change: str) -> None:
    episode, ports = finished(0)
    save_task(tmp_path, "acme", episode.kernel.entries(), ports.blobs)
    manifest = latest_manifest(tmp_path / "tasks" / "acme")
    assert manifest is not None
    (segment,) = manifest.segments
    data = {
        "no head of the log": manifest.to_bytes().replace(b'"log_head"', b'"log_sha256"'),
        "no head of a segment": replace(manifest, segments=(replace(segment, head=None),)).to_bytes(),
        "a head that is no digest": replace(manifest, segments=(replace(segment, head="none"),)).to_bytes(),
        "a head too many": replace(manifest, log_head=None, log_sha256="0" * 64).to_bytes(),
    }[change]

    with pytest.raises(StoredTaskError, match="not a manifest"):
        read_manifest(data, "here")
