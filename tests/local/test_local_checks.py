"""What a writer is given and what a manifest holds is checked before it is used: epochs, generations, field types."""

from __future__ import annotations

import json
from typing import Any

import pytest
from local_setup import finished

from limonium.accounting import CountedObjectStore
from limonium.local import StoredTaskError, load_tagged, load_task_from, save_task_to, tag_task, take_over
from limonium.local.layout import manifest_key
from limonium.memory import MemoryObjectStore


def _saved() -> MemoryObjectStore:
    memory = MemoryObjectStore()
    episode, ports = finished(0)
    save_task_to(memory, "acme", episode.kernel.entries(), ports.blobs, epoch=0)

    return memory


def _rewritten(memory: MemoryObjectStore, change: dict[str, Any], segment: dict[str, Any] | None = None) -> None:
    """Write the manifest of generation 1 again, with ``change`` made to it and ``segment`` to its first segment."""
    document = json.loads(memory.get(manifest_key("acme", 1)))
    document.update(change)
    document["segments"][0].update(segment or {})
    memory.put(manifest_key("acme", 1), json.dumps(document).encode())


@pytest.mark.parametrize("epoch", [-1, True, 1.0, "1"])
def test_an_epoch_that_is_not_a_whole_number_from_zero_is_not_written_with(epoch: Any) -> None:
    memory = _saved()
    episode, ports = finished(0)

    with pytest.raises(ValueError, match="not a whole number"):
        save_task_to(memory, "acme", episode.kernel.entries(), ports.blobs, epoch=epoch)


def test_a_manifest_that_names_another_generation_than_its_key_is_refused() -> None:
    memory = _saved()
    _rewritten(memory, {"generation": 7})

    with pytest.raises(StoredTaskError, match="names generation 7"):
        load_task_from(memory, "acme")

    with pytest.raises(StoredTaskError, match="names generation 7"):
        take_over(memory, "acme")

    assert memory.keys("tasks/acme/manifest/") == [manifest_key("acme", 1)]


@pytest.mark.parametrize(
    ("change", "segment"),
    [({}, {"first": "1"}), ({}, {"size": -1}), ({}, {"key": 7}), ({"sealed": "yes"}, {}), ({"entries": 1.0}, {})],
)
def test_a_manifest_whose_fields_are_not_of_their_types_is_refused(
    change: dict[str, Any], segment: dict[str, Any]
) -> None:
    memory = _saved()
    _rewritten(memory, change, segment)

    with pytest.raises(StoredTaskError, match="is not a manifest"):
        load_task_from(memory, "acme")


def test_a_generation_whose_manifest_names_another_is_not_tagged() -> None:
    memory = _saved()
    _rewritten(memory, {"generation": 7})

    with pytest.raises(StoredTaskError, match="names generation 7"):
        tag_task(memory, "first", "acme", 1)

    assert memory.keys("tags/") == []


@pytest.mark.parametrize("generation", [0, -1, True, 1.0])
def test_a_generation_that_is_not_a_whole_number_from_one_is_not_tagged(generation: Any) -> None:
    with pytest.raises(ValueError, match="not a whole number from 1"):
        tag_task(_saved(), "first", "acme", generation)


def test_a_tag_reads_its_manifest_once_and_uses_the_bytes_it_checked() -> None:
    memory = _saved()
    tag_task(memory, "first", "acme")
    counted = CountedObjectStore(memory)
    seen: list[str] = []
    get = counted.get

    def recorded(key: str, start: int = 0, end: int | None = None) -> bytes:
        seen.append(key)
        return get(key, start, end)

    counted.get = recorded  # type: ignore[method-assign]
    task = load_tagged(counted, "first")

    assert seen.count(manifest_key("acme", 1)) == 1
    assert task.manifest.generation == 1
