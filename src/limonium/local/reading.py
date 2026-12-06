"""Reading a manifest from its bytes, in the format tasks are written in or in the former one."""

from __future__ import annotations

import json
from typing import Any

from ..contract import CONTRACT_VERSION, is_digest
from .errors import StoredTaskError
from .manifest import FORMAT, FORMAT_WITHOUT_EPOCH, FORMER_FORMAT, Manifest, Segment

FORMATS = (FORMAT, FORMAT_WITHOUT_EPOCH, FORMER_FORMAT)


def read_manifest(data: bytes, where: str) -> Manifest:
    """Read a manifest written in this format or an earlier one, under this version of the contract.

    Raises:
        StoredTaskError: if ``data`` is not such a manifest. ``where`` names it in the message.
    """
    try:
        document: Any = json.loads(data)
        _expect(document["format"] in FORMATS and document["contract"] == CONTRACT_VERSION, where)
        current = document["format"] != FORMER_FORMAT
        manifest = Manifest(
            task=document["task"],
            generation=document["generation"],
            segments=tuple(Segment(**segment) for segment in document["segments"]),
            entries=document["entries"],
            log_head=document["log_head"] if current else None,
            state_hash=document["state_hash"],
            sealed=document["sealed"],
            blobs=tuple(document["blobs"]),
            log_sha256=None if current else document["log_sha256"],
            epoch=_epoch(document) if document["format"] == FORMAT else None,
        )
        _expect_types(manifest)
        heads = [manifest.log_head, *(segment.head for segment in manifest.segments)]

        # A manifest of the later formats names every head, and one of the first format names none.
        if any((head is not None and is_digest(head)) != current for head in heads):
            raise ValueError("the heads it names do not go with its format")
    except (ValueError, KeyError, TypeError) as error:
        raise StoredTaskError(f"{where} is not a manifest of {FORMAT}: {error}") from error

    return manifest


def _expect_types(manifest: Manifest) -> None:
    """Fail unless every field of ``manifest`` and of its segments holds a value of its type."""
    counts = [manifest.generation, manifest.entries]
    texts = [manifest.task, manifest.state_hash, *manifest.blobs]

    for segment in manifest.segments:
        counts += [segment.first, segment.last, segment.size]
        texts += [segment.key, segment.sha256]

    if not all(type(count) is int and count >= 0 for count in counts):
        raise ValueError("a count it names is not a whole number from 0")

    if not all(type(text) is str for text in texts) or type(manifest.sealed) is not bool:
        raise ValueError("a name, digest or flag it holds is not of its type")


def _epoch(document: Any) -> int:
    """Return the epoch a manifest names: a whole number, not below 0."""
    epoch = document["epoch"]

    if type(epoch) is not int or epoch < 0:
        raise ValueError(f"the epoch {epoch!r} is not a whole number from 0")

    return epoch


def _expect(holds: bool, where: str) -> None:
    if not holds:
        raise StoredTaskError(f"{where} is written in another format or under another version of the contract")
