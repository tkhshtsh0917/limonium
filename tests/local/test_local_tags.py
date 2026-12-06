"""A tag names one generation of a task, is written once, and reads that generation back as it was."""

from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest
from local_setup import finished, started
from world import scripted

from limonium.local import (
    DirectoryObjectStore,
    StoredTaskError,
    load_tagged,
    load_task_from,
    save_task,
    save_task_to,
    tag_names,
    tag_task,
    tagged,
    take_over,
)
from limonium.local.layout import manifest_key
from limonium.memory import MemoryObjectStore


def _in_two_generations() -> MemoryObjectStore:
    memory = MemoryObjectStore()
    episode, ports, rest = started(1, 1)
    save_task_to(memory, "acme", episode.kernel.entries(), ports.blobs)
    episode.step(scripted(rest)(episode.context()))
    save_task_to(memory, "acme", episode.kernel.entries(), ports.blobs)

    return memory


def test_a_tag_reads_the_generation_it_names_after_the_task_went_on() -> None:
    memory = _in_two_generations()

    assert tag_task(memory, "before", "acme", 1) == 1
    assert tag_task(memory, "latest", "acme") == 2

    take_over(memory, "acme")

    assert tagged(memory, "before") == ("acme", 1)
    assert load_tagged(memory, "before").entries == load_task_from(memory, "acme", 1).entries
    assert load_tagged(memory, "latest").manifest == load_task_from(memory, "acme", 2).manifest
    assert tag_names(memory) == ["before", "latest"]


def test_a_tag_is_written_once() -> None:
    memory = _in_two_generations()
    tag_task(memory, "point", "acme", 1)

    with pytest.raises(StoredTaskError, match="names a point already"):
        tag_task(memory, "point", "acme", 2)

    assert tagged(memory, "point") == ("acme", 1)


def test_a_tag_of_what_is_not_there_is_not_written() -> None:
    memory = _in_two_generations()

    with pytest.raises(StoredTaskError, match="no generation 3"):
        tag_task(memory, "point", "acme", 3)

    with pytest.raises(StoredTaskError, match="no task is kept as 'other'"):
        tag_task(memory, "point", "other")

    with pytest.raises(StoredTaskError, match="a tag cannot be the name '../up'"):
        tag_task(memory, "../up", "acme")

    assert tag_names(memory) == []


def test_a_tag_whose_manifest_was_put_in_place_of_another_is_refused() -> None:
    memory = _in_two_generations()
    tag_task(memory, "point", "acme", 1)
    manifest = memory.get(manifest_key("acme", 1))
    memory.put(manifest_key("acme", 1), manifest.replace(b'"sealed":false', b'"sealed":false ', 1))

    with pytest.raises(StoredTaskError, match="not the one 'point' named"):
        load_tagged(memory, "point")


@pytest.mark.parametrize(
    "document", [b"not json", b"{}", b'{"format":"limonium-tag@1","tag":"other","task":"acme","generation":1}']
)
def test_a_tag_that_cannot_be_read_says_so(document: bytes) -> None:
    memory = _in_two_generations()
    memory.put("tags/point.json", document)

    with pytest.raises(StoredTaskError, match="tags/point.json cannot be read"):
        load_tagged(memory, "point")

    with pytest.raises(StoredTaskError, match="there is no tag 'other'"):
        tagged(memory, "other")


def test_a_local_root_keeps_tags_under_the_same_keys(tmp_path: Path) -> None:
    episode, ports = finished(0)
    save_task(tmp_path, "acme", episode.kernel.entries(), ports.blobs)
    root = DirectoryObjectStore(tmp_path)
    tag_task(root, "point", "acme")

    assert json.loads((tmp_path / "tags" / "point.json").read_bytes())["generation"] == 1
    assert load_tagged(root, "point").entries == tuple(episode.kernel.entries())


def test_of_writers_that_race_to_tag_one_name_exactly_one_writes_it() -> None:
    memory = _in_two_generations()
    start, written = threading.Barrier(8), list[int]()

    def tag(generation: int) -> None:
        start.wait()

        try:
            tag_task(memory, "chosen", "acme", generation)
            written.append(generation)
        except StoredTaskError:
            pass

    threads = [threading.Thread(target=tag, args=(1 + number % 2,)) for number in range(8)]

    for thread in threads:
        thread.start()

    for thread in threads:
        thread.join()

    assert len(written) == 1
    assert tagged(memory, "chosen") == ("acme", written[0])
