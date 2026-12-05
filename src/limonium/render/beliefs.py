"""The renderer `belief_freeform@1`: another model writes notes on the task after every step.

The context is the guide, the question with its parts, the latest notes of the writer, the numbers
of the claims that can be cited, and the last step. The notes are shown as the writer wrote them.
What each of those claims says is for the notes to carry.

What the model wrote in the last step is shown without its thinking. Shown as it was written, the
renderer is `belief_freeform@0`.
"""

from __future__ import annotations

from typing import cast

from ..accounting import ByteEstimate
from ..calls import STATE_NOTES, purpose_of
from ..ports import Rendered, TaskView, TokenCounter
from .citable import citable_line
from .guides import STANDARD_GUIDE, Guide, guided_name, head
from .history import PastOutput, versioned
from .ledger.last_step import last_step
from .ledger.scene import Scene, section
from .parts import parts_lines


class BeliefFreeform:
    """Shows the question, the latest notes another model wrote on the task, the citable claims, and the last step."""

    def __init__(
        self,
        counter: TokenCounter | None = None,
        guide: Guide = STANDARD_GUIDE,
        past: PastOutput = PastOutput.OUTSIDE_THINKING,
    ) -> None:
        self._counter = counter or ByteEstimate()
        self._guide, self._past = guide, past
        self.name = guided_name(f"{versioned('belief_freeform', 0, past)}+{self._counter.name}", guide)

    def render(self, view: TaskView, budget: int) -> Rendered:
        """Return the context of ``view``. Only the documents of the last step give way to ``budget``."""
        notes = latest_notes(view)
        start = head(self._guide, view) + parts_lines(view)
        kept = section("Notes", ["(no notes yet)" if notes is None else notes]) + citable_line(view)
        allowance = max(budget - self._counter.count(start + kept), 0)
        text = start + kept + last_step(self._counter, Scene.of(view), allowance, self._past)

        return Rendered(text, self._counter.count(text))


def latest_notes(view: TaskView) -> str | None:
    """Return the notes the writer wrote last, or None if it has written none."""
    for entry in reversed(view.entries):
        if purpose_of(entry) == STATE_NOTES:
            return view.blobs.get(cast(str, entry.op.body["output_blob"])).decode("utf-8").strip()

    return None
