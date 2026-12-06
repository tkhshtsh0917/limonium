"""A task kept in any store of objects: the same keys and bytes as on local disk, read back and continued."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from local_setup import finished, started
from world import scripted

from limonium.local import (
    DirectoryObjectStore,
    StoredTaskError,
    load_task,
    load_task_from,
    save_task,
    save_task_to,
    task_names_in,
)
from limonium.local.layout import manifest_key
from limonium.memory import MemoryObjectStore

LOCK = "tasks/acme/writer.lock"


def _contents(store: DirectoryObjectStore | MemoryObjectStore) -> dict[str, bytes]:
    return {key: store.get(key) for key in store.keys()}


def test_a_store_in_memory_keeps_the_keys_and_bytes_a_local_root_keeps(tmp_path: Path) -> None:
    episode, ports, rest = started(1, 2)
    memory = MemoryObjectStore()

    for _ in range(2):
        save_task(tmp_path, "acme", episode.kernel.entries(), ports.blobs)
        save_task_to(memory, "acme", episode.kernel.entries(), ports.blobs)
        episode.step(scripted(rest)(episode.context()))

    # The lock that keeps a second local writer out is not part of the task.
    local = {key: data for key, data in _contents(DirectoryObjectStore(tmp_path)).items() if key != LOCK}
    read, kept = load_task_from(memory, "acme"), load_task(tmp_path, "acme")

    assert _contents(memory) == local
    assert (read.entries, read.manifest) == (kept.entries, kept.manifest)


def test_a_task_read_from_a_store_is_its_log_and_its_blobs_at_any_generation() -> None:
    episode, ports, rest = started(1, 1)
    memory = MemoryObjectStore()
    save_task_to(memory, "acme", episode.kernel.entries(), ports.blobs)
    first = tuple(episode.kernel.entries())
    episode.step(scripted(rest)(episode.context()))

    assert save_task_to(memory, "acme", episode.kernel.entries(), ports.blobs) == 2
    assert load_task_from(memory, "acme").entries == tuple(episode.kernel.entries())
    assert load_task_from(memory, "acme", 1).entries == first

    for blob in load_task_from(memory, "acme").manifest.blobs:
        assert load_task_from(memory, "acme").blobs.get(blob) == ports.blobs.get(blob)


def test_the_names_of_a_store_are_those_of_the_tasks_with_a_manifest() -> None:
    memory = MemoryObjectStore()

    for index, name in enumerate(["zeta", "acme"]):
        episode, ports = finished(index)
        save_task_to(memory, name, episode.kernel.entries(), ports.blobs)

    memory.put("tasks/lost/log/00000000000000000001-00000000000000000001.jsonl", b"{}\n")

    assert task_names_in(memory) == ["acme", "zeta"]
    assert task_names_in(MemoryObjectStore()) == []


def test_a_store_without_the_task_or_its_generation_says_so() -> None:
    memory = MemoryObjectStore()
    episode, ports = finished(0)
    save_task_to(memory, "acme", episode.kernel.entries(), ports.blobs)

    with pytest.raises(StoredTaskError, match="no task is kept as 'other'"):
        load_task_from(memory, "other")

    with pytest.raises(StoredTaskError, match="no generation 2"):
        load_task_from(memory, "acme", 2)


@pytest.mark.parametrize("key", ["../../elsewhere.jsonl", "log/.hidden.jsonl", "log//twice.jsonl"])
def test_a_manifest_that_names_a_segment_by_no_key_is_not_followed(key: str) -> None:
    memory = MemoryObjectStore()
    episode, ports = finished(0)
    save_task_to(memory, "acme", episode.kernel.entries(), ports.blobs)
    document = json.loads(memory.get(manifest_key("acme", 1)))
    document["segments"][0]["key"] = key
    memory.put(manifest_key("acme", 1), json.dumps(document).encode())

    with pytest.raises(StoredTaskError, match="which is not a key"):
        load_task_from(memory, "acme")
