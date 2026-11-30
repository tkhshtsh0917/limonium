"""A task written to disk and read back is the same task, and can be continued in later generations."""

from __future__ import annotations

from pathlib import Path

from local_setup import finished, started
from world import scripted

from limonium.contract import state_hash
from limonium.gates import WindowDetection
from limonium.local import FORMAT, load_task, save_task, task_names
from limonium.render import Ledger
from limonium.replay import replay
from limonium.trajectory import check_views


def test_a_task_read_back_holds_the_same_log_and_the_blobs_to_replay_it(tmp_path: Path) -> None:
    episode, ports = finished(1)

    assert save_task(tmp_path, "nagoya", episode.kernel.entries(), ports.blobs) == 1

    saved = load_task(tmp_path, "nagoya")

    assert saved.entries == tuple(episode.kernel.entries())
    assert saved.manifest.sealed and saved.manifest.task == saved.entries[0].op.task
    check_views(saved.entries, saved.blobs, Ledger(), WindowDetection())
    again = replay(saved.entries, saved.blobs, Ledger(), WindowDetection())
    assert state_hash(again.kernel.state) == state_hash(episode.kernel.state)


def test_writing_a_task_again_adds_only_what_is_new(tmp_path: Path) -> None:
    episode, ports, rest = started(1, 2)

    assert save_task(tmp_path, "run", episode.kernel.entries(), ports.blobs) == 1
    assert save_task(tmp_path, "run", episode.kernel.entries(), ports.blobs) == 1
    first = load_task(tmp_path, "run")
    assert not first.manifest.sealed

    policy = scripted(rest)

    while not episode.done:
        episode.step(policy(episode.context()))

    assert save_task(tmp_path, "run", episode.kernel.entries(), ports.blobs) == 2

    saved = load_task(tmp_path, "run")

    assert saved.entries == tuple(episode.kernel.entries())
    assert len(saved.manifest.segments) == 2 and saved.manifest.sealed
    assert load_task(tmp_path, "run", generation=1).entries == saved.entries[: first.manifest.entries]
    assert sorted(path.name for path in (tmp_path / "tasks" / "run" / "manifest").iterdir()) == [
        f"{1:020}.json",
        f"{2:020}.json",
    ]


def test_tasks_under_one_root_share_their_blobs_and_are_listed_by_name(tmp_path: Path) -> None:
    for index, name in enumerate(["first", "second", "third"]):
        episode, ports = finished(index)
        save_task(tmp_path, name, episode.kernel.entries(), ports.blobs)

    needed = {blob for name in task_names(tmp_path) for blob in load_task(tmp_path, name).manifest.blobs}
    kept = [path.name for path in (tmp_path / "blobs").rglob("*") if path.is_file()]

    assert task_names(tmp_path) == ["first", "second", "third"]
    assert sorted(kept) == sorted(needed)


def test_a_manifest_names_its_format_and_every_blob_of_its_task(tmp_path: Path) -> None:
    episode, ports = finished(0)
    save_task(tmp_path, "acme", episode.kernel.entries(), ports.blobs)
    manifest = (tmp_path / "tasks" / "acme" / "manifest" / f"{1:020}.json").read_bytes()

    named = load_task(tmp_path, "acme").manifest.blobs
    fields = ("raw_blob", "text_blob", "config_hash", "view_hash", "input_blob", "output_blob", "answer_blob")
    expected = {
        entry.op.body[field] for entry in episode.kernel.entries() for field in fields if field in entry.op.body
    }

    assert f'"format":"{FORMAT}"'.encode() in manifest
    assert expected <= set(named) and all(blob in ports.blobs for blob in named)
    assert task_names(tmp_path / "nothing here") == []
