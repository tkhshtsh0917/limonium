"""The renderer `belief_freeform@0`: another model writes notes on the task after every step.

The context is the guide, the question with its parts, the latest notes of the writer, and the last
step. The notes are shown as the writer wrote them. Whether they carry the numbers of the claims
the policy may cite is up to the writer.
"""

from __future__ import annotations

import json
from typing import cast

from ..accounting import ByteEstimate
from ..calls import EXTRACTOR, STATE_NOTES, WRITTEN
from ..contract import OpType
from ..ports import Rendered, TaskView, TokenCounter
from .guides import STANDARD_GUIDE, Guide, guided_name, head
from .ledger.last_step import last_step
from .ledger.scene import Scene, section
from .parts import parts_lines


class BeliefFreeform:
    """Shows the question, the latest notes another model wrote on the task, and the last step."""

    def __init__(self, counter: TokenCounter | None = None, guide: Guide = STANDARD_GUIDE) -> None:
        self._counter = counter or ByteEstimate()
        self._guide = guide
        self.name = guided_name(f"belief_freeform@0+{self._counter.name}", guide)

    def render(self, view: TaskView, budget: int) -> Rendered:
        """Return the context of ``view``. Only the documents of the last step give way to ``budget``."""
        notes = latest_notes(view)
        start = head(self._guide, view) + parts_lines(view)
        kept = section("Notes", ["(no notes yet)" if notes is None else notes])
        allowance = max(budget - self._counter.count(start + kept), 0)
        text = start + kept + last_step(self._counter, Scene.of(view), allowance)

        return Rendered(text, self._counter.count(text))


def latest_notes(view: TaskView) -> str | None:
    """Return the notes the writer wrote last, or None if it has written none."""
    for entry in reversed(view.entries):
        body = entry.op.body

        if entry.op.type is not OpType.MODEL_CALLED or body["role"] != EXTRACTOR:
            continue

        settings = cast(str, body["params_hash"])

        if settings in view.blobs and json.loads(view.blobs.get(settings)).get(WRITTEN) == STATE_NOTES:
            return view.blobs.get(cast(str, body["output_blob"])).decode("utf-8").strip()

    return None
