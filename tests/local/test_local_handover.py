"""A task handed over to a writer of the next epoch: the same log, and the writers of an earlier epoch stopped."""

from __future__ import annotations

from dataclasses import replace

import pytest
from local_setup import finished, started
from world import scripted

from limonium.local import FORMAT, StoredTaskError, TaskTakenOver, load_task_from, save_task_to, take_over
from limonium.local.layout import manifest_key
from limonium.local.lines import log_digest
from limonium.local.segments import write_segment
from limonium.memory import MemoryObjectStore


def test_taking_over_writes_the_same_task_at_the_next_epoch() -> None:
    memory = MemoryObjectStore()
    episode, ports = finished(0)
    save_task_to(memory, "acme", episode.kernel.entries(), ports.blobs, epoch=0)
    before = load_task_from(memory, "acme")

    assert take_over(memory, "acme") == 1
    assert take_over(memory, "acme") == 2

    after = load_task_from(memory, "acme")

    assert (after.manifest.generation, after.manifest.epoch, after.manifest.format) == (3, 2, FORMAT)
    assert after.entries == before.entries
    assert replace(after.manifest, generation=1, epoch=0) == before.manifest


def test_a_writer_of_an_earlier_epoch_stops_before_it_writes() -> None:
    memory = MemoryObjectStore()
    episode, ports, rest = started(1, 1)
    save_task_to(memory, "acme", episode.kernel.entries(), ports.blobs, epoch=0)
    epoch = take_over(memory, "acme")
    episode.step(scripted(rest)(episode.context()))
    keys = memory.keys()

    with pytest.raises(TaskTakenOver, match="taken over at epoch 1"):
        save_task_to(memory, "acme", episode.kernel.entries(), ports.blobs, epoch=0)

    assert memory.keys() == keys
    assert save_task_to(memory, "acme", episode.kernel.entries(), ports.blobs, epoch=epoch) == 3


def test_an_epoch_that_was_never_taken_is_refused() -> None:
    memory = MemoryObjectStore()
    episode, ports = finished(0)

    with pytest.raises(StoredTaskError, match="take it over first") as refused:
        save_task_to(memory, "acme", episode.kernel.entries(), ports.blobs, epoch=1)

    assert not isinstance(refused.value, TaskTakenOver)
    assert memory.keys() == []


class _TakenOverWhileWriting(MemoryObjectStore):
    """A store in which another writer takes the task over once the first segment of a save is written."""

    taken = False

    def put(self, key: str, data: bytes) -> None:
        super().put(key, data)

        if "/log/" in key and not self.taken:
            self.taken = True
            take_over(self, "acme")


def test_a_writer_whose_task_was_taken_over_while_it_wrote_stops_at_its_commit() -> None:
    memory = _TakenOverWhileWriting()
    episode, ports, rest = started(1, 1)
    memory.taken = True
    save_task_to(memory, "acme", episode.kernel.entries(), ports.blobs, epoch=0)
    memory.taken = False
    episode.step(scripted(rest)(episode.context()))

    with pytest.raises(TaskTakenOver):
        save_task_to(memory, "acme", episode.kernel.entries(), ports.blobs, epoch=0)

    assert load_task_from(memory, "acme").manifest.generation == 2


def test_writers_that_write_the_same_entries_differently_write_under_different_keys() -> None:
    memory = MemoryObjectStore()
    one, two = finished(0)[0].kernel.entries()[:3], finished(1)[0].kernel.entries()[:3]
    first, second = write_segment(memory, "acme", one, 0), write_segment(memory, "acme", two, 0)

    assert (first.first, first.last) == (second.first, second.last)
    assert first.key != second.key
    assert len(memory.keys()) == 2


@pytest.mark.parametrize("former", ["without epoch", "without heads"])
def test_a_task_of_an_earlier_format_is_taken_over_into_this_one(former: str) -> None:
    memory = MemoryObjectStore()
    episode, ports = finished(0)
    save_task_to(memory, "acme", episode.kernel.entries(), ports.blobs)
    saved = load_task_from(memory, "acme")
    earlier = replace(saved.manifest, epoch=None)

    if former == "without heads":
        segments = tuple(replace(segment, head=None) for segment in earlier.segments)
        earlier = replace(earlier, log_head=None, log_sha256=log_digest(saved.entries), segments=segments)

    memory.put(manifest_key("acme", 1), earlier.to_bytes())

    assert take_over(memory, "acme") == 1
    assert load_task_from(memory, "acme").manifest == replace(saved.manifest, generation=2, epoch=1)


def test_a_task_that_is_not_kept_cannot_be_taken_over() -> None:
    with pytest.raises(StoredTaskError, match="no task is kept as 'acme'"):
        take_over(MemoryObjectStore(), "acme")
