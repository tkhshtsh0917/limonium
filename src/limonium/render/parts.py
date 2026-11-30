"""The parts of the question of a task, as the renderers that do not show its questions otherwise name them."""

from __future__ import annotations

from typing import cast

from ..contract import OpType
from ..ports import TaskView
from ..symbols import Symbols


def parts_lines(view: TaskView) -> str:
    """Return the parts the task was opened with, each by its symbol, or nothing if it has none.

    The lines name the parts only, not whether they are closed, so that they stay the same from one
    step to the next.
    """
    names = Symbols.of(view.state).names()
    parts = [
        f"{names[cast(str, entry.op.body['question_id'])]}: {entry.op.body['text']}\n"
        for entry in view.entries
        if entry.op.type is OpType.QUESTION_OPENED and entry.op.step == 0 and "parent" in entry.op.body
    ]

    return "Parts of the question, each to be closed before it is answered:\n" + "".join(parts) if parts else ""
