"""What happened in a step, as lines of text: shared by the renderers that show history."""

from __future__ import annotations

from collections.abc import Callable
from typing import cast

from ..contract import Entry, OpType
from ..ports import TaskView


def whole(text: str) -> str:
    """Show a document as it is."""
    return text


def step_lines(entry: Entry, view: TaskView, names: dict[str, str], shown: Callable[[str], str] = whole) -> list[str]:
    """Return the lines that ``entry`` adds to the account of its step.

    ``names`` gives the symbol of every claim and question. ``shown`` decides how much of a fetched
    document appears.
    """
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
        return [f"Document {field('url')}", shown(document_text(view, field("raw_blob")))]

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


def document_text(view: TaskView, raw_blob: str) -> str:
    """Return the text that was extracted from ``raw_blob``."""
    text_blob = next(text for text, raw_blobs in view.state.texts.items() if raw_blob in raw_blobs)

    return view.blobs.get(text_blob).decode("utf-8")


def _rejection(entry: Entry) -> str:
    body = entry.op.body
    detail = cast("dict[str, object]", body.get("detail", {}))
    shown = next((str(detail[key]) for key in ("quote", "reference", "url", "fragment") if key in detail), "")
    suffix = f': "{shown}"' if shown else ""

    return f"Not accepted ({body['kind']}, {body['reason_code']}){suffix}"
