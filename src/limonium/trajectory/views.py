"""Checking the contexts of a log: each is rendered again from the log before it."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import cast

from ..contract import Entry, OpType, blob_id, fold
from ..episode import HARNESS
from ..ports import BlobStore, Exhaustion, Renderer, TaskView
from .records import TrajectoryError


def check_views(entries: Sequence[Entry], blobs: BlobStore, renderer: Renderer, exhaustion: Exhaustion) -> None:
    """Render every context of the log ``entries`` again from the log before it, and compare it with what was recorded.

    The renderer and the detector must be the ones the task was opened with.

    Raises:
        TrajectoryError: if they are not, or if a context comes out differently.
    """
    opening = fold(entries[:1]).opening
    versions = cast("Mapping[str, str]", opening.versions)
    limits = json.loads(blobs.get(opening.config_hash))["settings"][HARNESS]

    for component, given in (("renderer", renderer.name), ("exhaustion", exhaustion.name)):
        if versions.get(component) != given:
            raise TrajectoryError(f"the task was opened with the {component} {versions.get(component)}, not {given}")

    for position, entry in enumerate(entries):
        if entry.op.type is OpType.VIEW_RENDERED:
            before = entries[:position]
            view = TaskView(fold(before), before, blobs)
            shown = replace(view, exhausted=exhaustion.exhausted(view, entry.op.step, limits["max_steps"]))
            again = renderer.render(shown, cast(int, entry.op.body["budget"]))

            if blob_id(again.text.encode("utf-8")) != entry.op.body["view_hash"]:
                raise TrajectoryError(f"the context of step {entry.op.step} comes out differently when rendered again")
