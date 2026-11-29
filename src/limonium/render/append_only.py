"""The renderer `append_only@0`: the plain baseline that other renderers are compared with.

The context is the guide, the question, and then everything that happened, step by step: what the
model wrote and what came back. Nothing is rearranged or summarized, so each context starts with the
one before it. When the budget is exceeded, the oldest steps are left out.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import cast

from ..accounting import ByteEstimate
from ..contract import Entry, OpType
from ..kernel import quote_limits_of
from ..ports import Rendered, TaskView, TokenCounter
from ..symbols import Symbols
from .guide import guide


class AppendOnly:
    """Shows the whole history in the order it happened, dropping the oldest steps when it must."""

    def __init__(self, counter: TokenCounter | None = None) -> None:
        self._counter = counter or ByteEstimate()
        self.name = f"append_only@0+{self._counter.name}"

    def render(self, view: TaskView, budget: int) -> Rendered:
        """Return the history of ``view`` within ``budget`` tokens, if dropping old steps can reach it."""
        head = f"{guide(quote_limits_of(view.state, view.blobs))}\nQuestion: {view.state.opening.question_text}\n"
        steps = list(_steps(view))
        omitted = 0

        while len(steps) > 1 and self._counter.count(_join(head, omitted, steps)) > budget:
            steps.pop(0)
            omitted += 1

        text = _join(head, omitted, steps)

        return Rendered(text, self._counter.count(text))


def _join(head: str, omitted: int, steps: list[str]) -> str:
    note = [f"\n({omitted} earlier steps are not shown.)\n"] if omitted else []

    return "".join([head, *note, *steps])


def _steps(view: TaskView) -> Iterator[str]:
    """Yield, for every step that has taken place, what the model wrote and what followed."""
    names = Symbols.of(view.state).names()
    text_of = {raw_blob: text_blob for text_blob, raw_blobs in view.state.texts.items() for raw_blob in raw_blobs}
    lines: list[str] = []
    step = 0

    for entry in view.entries:
        if entry.op.step != step:
            if lines:
                yield _block(step, lines)

            step, lines = entry.op.step, []

        if step > 0:
            lines.extend(_lines(entry, view, names, text_of))

    if lines:
        yield _block(step, lines)


def _block(step: int, lines: list[str]) -> str:
    return f"\n--- Step {step} ---\n" + "\n".join(lines) + "\n"


def _lines(entry: Entry, view: TaskView, names: dict[str, str], text_of: dict[str, str]) -> list[str]:
    op, body = entry.op, entry.op.body

    def field(name: str) -> str:
        return cast(str, body[name])

    if op.type is OpType.MODEL_CALLED and body["role"] == "policy":
        return [view.blobs.get(field("output_blob")).decode("utf-8")]

    if op.type is OpType.QUERY_ISSUED:
        return [f"Search: {field('text')}"]

    if op.type is OpType.QUERY_RETURNED:
        return [] if body["results"] else ["No results."]

    if op.type is OpType.SOURCE_FETCHED:
        text = view.blobs.get(text_of[field("raw_blob")]).decode("utf-8")

        return [f"Document {field('url')}", text]

    if op.type is OpType.CLAIM_NOTED:
        return [f"Noted {names[field('claim_id')]}: {field('text')}"]

    if op.type is OpType.LINK_ANCHORED:
        return [f"Quote anchored for {names[field('claim_id')]}."]

    if op.type is OpType.QUESTION_OPENED:
        return [f"Opened {names[field('question_id')]}: {field('text')}"]

    if op.type is OpType.QUESTION_CLOSED:
        return [f"Closed {names[field('question_id')]} ({field('outcome')})."]

    if op.type is OpType.PROPOSAL_REJECTED:
        return [_rejection(entry)]

    if op.type is OpType.STOP_VETOED:
        reasons = ", ".join(cast("tuple[str, ...]", body["reasons"]))

        return [f"The answer was not accepted: {reasons}."]

    return []


def _rejection(entry: Entry) -> str:
    body = entry.op.body
    detail = cast("dict[str, object]", body.get("detail", {}))
    shown = next((str(detail[key]) for key in ("quote", "reference", "url", "fragment") if key in detail), "")
    suffix = f': "{shown}"' if shown else ""

    return f"Not accepted ({body['kind']}, {body['reason_code']}){suffix}"
