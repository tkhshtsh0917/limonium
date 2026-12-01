"""What follows a fetched source in the log: its earlier content invalidated, and its text extracted."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, cast

from ..contract import Entry, OpType, live_contents
from ..ports import Extractor
from .names import KERNEL

if TYPE_CHECKING:
    from .kernel import Kernel


def finish_source(kernel: Kernel, extractor: Extractor, url: str, raw_blob: str, status: int) -> str:
    """Record what follows the fetch of ``raw_blob`` from ``url``, and return the blob of its text.

    A fetch that succeeded invalidates every other content the URL is known to serve. Content that
    was invalidated already is not invalidated again, and a text extracted already is not recorded again.
    """
    succeeded = 200 <= status < 300
    replaced = [blob for blob in live_contents(kernel.state, url) if blob != raw_blob and succeeded]

    for old_blob in replaced:
        body = {"url": url, "old_raw_blob": old_blob, "new_raw_blob": raw_blob}
        kernel.record(OpType.SOURCE_INVALIDATED, KERNEL, body)

    text_blob = kernel.blobs.put(extractor.extract(kernel.blobs.get(raw_blob)))
    body = {"raw_blob": raw_blob, "text_blob": text_blob, "extractor": extractor.name}
    kernel.record(OpType.TEXT_EXTRACTED, KERNEL, body)

    return text_blob


def unfinished_source(entries: Sequence[Entry]) -> tuple[str, str, int] | None:
    """Return the URL, raw blob and status of the last fetch, if nothing but invalidations follows it in ``entries``.

    That is how the log looks when the process that recorded the fetch stopped before it was done.
    """
    for index in range(len(entries) - 1, -1, -1):
        op = entries[index].op

        if op.type is OpType.SOURCE_FETCHED:
            body = op.body
            return cast(str, body["url"]), cast(str, body["raw_blob"]), cast(int, body["http_status"])

        if op.type is not OpType.SOURCE_INVALIDATED:
            return None

    return None
