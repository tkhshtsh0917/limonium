"""Tags: names for one generation of a task, written once, so that the same name always reads the same point."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from ..contract import CanonicalValue, canonical_bytes
from ..ports import ObjectNotFound, ObjectStore
from .blobs import ObjectBlobStore
from .errors import StoredTaskError
from .layout import latest_generation, manifest_in, manifest_key, tag_key
from .loading import SavedTask, checked_task

TAG_FORMAT = "limonium-tag@1"


def tag_task(store: ObjectStore, tag: str, name: str, generation: int | None = None) -> int:
    """Name ``generation`` (the latest if None) of the task kept under ``name`` by ``tag``, and return the generation.

    The tag holds the digest of that generation's manifest, and is written only if no tag of that name exists.

    Raises:
        StoredTaskError: if ``tag`` or ``name`` cannot be used, the task has no such generation, its
            manifest cannot be read or names another generation, or a tag of that name exists.
        ValueError: if ``generation`` is not a whole number from 1.
    """
    if generation is not None and (type(generation) is not int or generation < 1):
        raise ValueError(f"the generation {generation!r} is not a whole number from 1")

    key = tag_key(tag)
    chosen = latest_generation(store, name) if generation is None else generation

    if chosen == 0 and generation is None:
        raise StoredTaskError(f"no task is kept as {name!r}")

    data = _manifest_bytes(store, name, chosen)
    manifest_in(data, name, chosen)
    document: dict[str, CanonicalValue] = {
        "format": TAG_FORMAT,
        "tag": tag,
        "task": name,
        "generation": chosen,
        "manifest_sha256": hashlib.sha256(data).hexdigest(),
    }

    if not store.put_new(key, canonical_bytes(document)):
        raise StoredTaskError(f"the tag {tag!r} names a point already: give the new one another name")

    return chosen


def tagged(store: ObjectStore, tag: str) -> tuple[str, int]:
    """Return the task and the generation ``tag`` names.

    Raises:
        StoredTaskError: if there is no such tag, or it cannot be read.
    """
    name, generation, _ = _read_tag(store, tag)

    return name, generation


def load_tagged(store: ObjectStore, tag: str) -> SavedTask:
    """Read the task as it was at the generation ``tag`` names, as `load_task_from` reads it.

    Raises:
        StoredTaskError: if there is no such tag, the manifest it names is no longer the one it was
            when it was tagged, or the task does not agree with itself.
    """
    name, generation, digest = _read_tag(store, tag)
    data = _manifest_bytes(store, name, generation)

    if hashlib.sha256(data).hexdigest() != digest:
        raise StoredTaskError(f"generation {generation} of {name!r} is not the one {tag!r} named")

    # The bytes whose digest was checked are the ones read as the manifest.
    return checked_task(store, ObjectBlobStore(store), name, manifest_in(data, name, generation))


def tag_names(store: ObjectStore) -> list[str]:
    """Return, in order, the names of the tags ``store`` holds."""
    names = (key[len("tags/") : -len(".json")] for key in store.keys("tags/") if key.endswith(".json"))

    return [name for name in names if "/" not in name]


def _read_tag(store: ObjectStore, tag: str) -> tuple[str, int, str]:
    key = tag_key(tag)

    try:
        data = store.get(key)
    except ObjectNotFound:
        raise StoredTaskError(f"there is no tag {tag!r}") from None

    try:
        return _parsed(json.loads(data), tag)
    except (ValueError, KeyError, TypeError) as error:
        raise StoredTaskError(f"{key} cannot be read: {error}") from error


def _parsed(document: Any, tag: str) -> tuple[str, int, str]:
    """Return the task, the generation and the digest of its manifest that the tag ``document`` names."""
    if document["format"] != TAG_FORMAT or document["tag"] != tag:
        raise ValueError(f"it is not a tag of {TAG_FORMAT} named {tag!r}")

    name, generation, digest = document["task"], document["generation"], document["manifest_sha256"]

    if type(generation) is not int or not isinstance(name, str) or not isinstance(digest, str):
        raise ValueError("it does not name a task, a generation and a digest")

    return name, generation, digest


def _manifest_bytes(store: ObjectStore, name: str, generation: int) -> bytes:
    try:
        return store.get(manifest_key(name, generation))
    except ObjectNotFound:
        raise StoredTaskError(f"{name!r} has no generation {generation}") from None
