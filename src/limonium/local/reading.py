"""Reading a manifest from its bytes, in the format tasks are written in or in the former one."""

from __future__ import annotations

import json
from typing import Any

from ..contract import CONTRACT_VERSION, is_digest
from .errors import StoredTaskError
from .manifest import FORMAT, FORMER_FORMAT, Manifest, Segment


def read_manifest(data: bytes, where: str) -> Manifest:
    """Read a manifest written in this format or the former one, under this version of the contract.

    Raises:
        StoredTaskError: if ``data`` is not such a manifest. ``where`` names it in the message.
    """
    try:
        document: Any = json.loads(data)
        _expect(document["format"] in (FORMAT, FORMER_FORMAT) and document["contract"] == CONTRACT_VERSION, where)
        current = document["format"] == FORMAT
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
        )
        heads = [manifest.log_head, *(segment.head for segment in manifest.segments)]

        # A manifest of this format names every head, and one of the former format names none.
        if any((head is not None and is_digest(head)) != current for head in heads):
            raise ValueError("the heads it names do not go with its format")
    except (ValueError, KeyError, TypeError) as error:
        raise StoredTaskError(f"{where} is not a manifest of {FORMAT}: {error}") from error

    return manifest


def _expect(holds: bool, where: str) -> None:
    if not holds:
        raise StoredTaskError(f"{where} is written in another format or under another version of the contract")
