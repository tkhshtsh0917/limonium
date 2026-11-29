"""Helpers shared by the tests of the kernel, the episode and the renderers."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import replace
from typing import Any, cast

from limonium import BlobStore, Exhaustion, Renderer, TaskView
from limonium.contract import CanonicalValue, Entry, Op, OpType, blob_id, canonical_bytes, fold


def fields(op: Op) -> dict[str, Any]:
    """The body of ``op`` as plain data, for comparing with what a test expects."""
    body: dict[str, Any] = json.loads(canonical_bytes(op.body))

    return body


def plain(value: CanonicalValue) -> Any:
    """A canonical value as plain data."""
    return json.loads(canonical_bytes(value))


def rendered_again(
    entries: Sequence[Entry],
    blobs: BlobStore,
    renderer: Renderer,
    exhaustion: Exhaustion | None = None,
    max_steps: int = 16,
) -> list[tuple[Any, Any]]:
    """Pair every context a log recorded with what rendering the log up to that point gives again.

    Each side is the hash of the context and the memo that went with it. With ``exhaustion``, the
    questions it finds exhausted are shown to the renderer, as an episode does.
    """
    pairs = []

    for position, entry in enumerate(entries):
        if entry.op.type is OpType.VIEW_RENDERED:
            before = entries[:position]
            view = TaskView(fold(before), before, blobs)

            if exhaustion is not None:
                view = replace(view, exhausted=exhaustion.exhausted(view, entry.op.step, max_steps))

            again = renderer.render(view, cast(int, entry.op.body["budget"]))
            recorded = fields(entry.op)
            pairs.append(
                (
                    (recorded["view_hash"], recorded.get("memo")),
                    (blob_id(again.text.encode()), None if again.memo is None else plain(again.memo)),
                )
            )

    return pairs
