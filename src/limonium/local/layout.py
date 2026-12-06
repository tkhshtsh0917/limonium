"""Where the parts of a task lie in a store of objects, and the names a task may be kept under.

    blobs/{aa}/{bb}/{sha256}
    tasks/{name}/log/{first_seq:020}-{last_seq:020}.{sha256[:16]}.jsonl
    tasks/{name}/manifest/{generation:020}.json
    tags/{tag}.json

A local root keeps the same keys as paths below it, so its files are those of the store.
"""

from __future__ import annotations

import re
from pathlib import Path

from ..ports import ObjectNotFound, ObjectStore
from .errors import StoredTaskError
from .manifest import Manifest
from .reading import read_manifest

_NAME = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9._-]{0,199}")
_MANIFEST = re.compile(r"\d{20}\.json")


def task_prefix(name: str) -> str:
    """Return the prefix of the keys of the task kept under ``name``.

    Raises:
        StoredTaskError: if ``name`` is not 1 to 200 letters, digits, dots, underscores or hyphens,
            not starting with a dot.
    """
    return f"tasks/{_named(name, 'a task cannot be kept under')}/"


def tag_key(tag: str) -> str:
    """Return the key of the tag ``tag``.

    Raises:
        StoredTaskError: if ``tag`` does not follow the rule of the names of tasks.
    """
    return f"tags/{_named(tag, 'a tag cannot be')}.json"


def _named(name: str, refusal: str) -> str:
    if not _NAME.fullmatch(name):
        raise StoredTaskError(f"{refusal} the name {name!r}")

    return name


def task_directory(root: Path, name: str) -> Path:
    """Return the directory, below the local ``root``, that holds the keys of the task kept under ``name``.

    Raises:
        StoredTaskError: if ``name`` cannot be used.
    """
    return root.joinpath(*task_prefix(name).split("/")[:-1])


def segment_key(first: int, last: int, digest: str) -> str:
    """Return where, below the prefix of its task, the segment of entries ``first`` to ``last`` lies.

    The key names the start of the ``digest`` of the segment's bytes, so that writers who write the
    same entries differently never write under one key.
    """
    return f"{segment_prefix(first)}{last:020}.{digest[:16]}.jsonl"


def segment_prefix(first: int) -> str:
    """Return how the key of every segment that starts at entry ``first`` begins, in this format or the former."""
    return f"log/{first:020}-"


def manifest_key(name: str, generation: int) -> str:
    """Return the key of the manifest of ``generation`` of the task kept under ``name``."""
    return f"{task_prefix(name)}manifest/{generation:020}.json"


def latest_generation(store: ObjectStore, name: str) -> int:
    """Return the latest generation of the task kept under ``name`` in ``store``, or 0 if it has none."""
    prefix = f"{task_prefix(name)}manifest/"
    found = (key[len(prefix) :] for key in store.keys(prefix))

    return max((int(rest[:20]) for rest in found if _MANIFEST.fullmatch(rest)), default=0)


def latest_manifest(store: ObjectStore, name: str) -> Manifest | None:
    """Return the manifest of the latest generation of the task kept under ``name``, or None if it has none.

    Raises:
        StoredTaskError: if that manifest cannot be read.
    """
    generation = latest_generation(store, name)

    return None if generation == 0 else manifest_of(store, name, generation)


def manifest_of(store: ObjectStore, name: str, generation: int) -> Manifest:
    """Return the manifest of ``generation`` of the task kept under ``name`` in ``store``.

    Raises:
        StoredTaskError: if there is no such generation, or its manifest cannot be read.
    """
    try:
        data = store.get(manifest_key(name, generation))
    except ObjectNotFound:
        raise StoredTaskError(f"{name!r} has no generation {generation}") from None

    return manifest_in(data, name, generation)


def manifest_in(data: bytes, name: str, generation: int) -> Manifest:
    """Read ``data`` as the manifest of ``generation`` of the task kept under ``name``.

    Raises:
        StoredTaskError: if ``data`` is not a manifest, or it names another generation.
    """
    key = manifest_key(name, generation)
    manifest = read_manifest(data, key)

    if manifest.generation != generation:
        raise StoredTaskError(f"{key} names generation {manifest.generation}")

    return manifest
