"""What happened in a step, as lines of text: shared by the renderers that show history."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from enum import StrEnum
from typing import Any, cast

from ..calls import is_policy_call
from ..contract import Entry, OpType, QuoteRejection
from ..gates import CITED_NOT_CITABLE, CONFLICT_BLOCKING, REQUIRED_OPEN, UNKNOWN_REFERENCE
from ..parse import outside_thinking
from ..ports import TaskView

_WHY_NOT = {
    UNKNOWN_REFERENCE: "it cites a claim that is not known",
    CITED_NOT_CITABLE: "it cites a claim that cannot be cited yet",
    REQUIRED_OPEN: "a question the task asks is still open (close it with claims, or give it up)",
    CONFLICT_BLOCKING: "a claim on a question it rests on is contested",
}

_Body = Mapping[str, Any]

# What to do next, after a rejection the model keeps running into.
_NEXT = {
    QuoteRejection.NOT_FOUND_AGAIN.value: "It was not found before either: copy the words of a document as they stand, "
    "or take the claim back."
}


class PastOutput(StrEnum):
    """How a renderer shows what the model wrote in a step before: without its thinking, or as it was written.

    Without its thinking, the context is the same whatever the model's template opened its turn with,
    and whether or not it thought; what is left is what the parser read.
    """

    OUTSIDE_THINKING = "outside_thinking"
    AS_WRITTEN = "as_written"


def versioned(renderer: str, shown_as_written: int, past: PastOutput) -> str:
    """Return the name and version of ``renderer``: the one after ``shown_as_written`` unless past outputs are shown as written."""
    return f"{renderer}@{shown_as_written if past is PastOutput.AS_WRITTEN else shown_as_written + 1}"


def whole(text: str) -> str:
    """Show a document as it is."""
    return text


def step_lines(
    entry: Entry,
    view: TaskView,
    names: dict[str, str],
    shown: Callable[[str], str] = whole,
    past: PastOutput = PastOutput.OUTSIDE_THINKING,
) -> list[str]:
    """Return the lines that ``entry`` adds to the account of its step.

    ``names`` gives the symbol of every claim and question. ``shown`` decides how much of a fetched
    document appears, and ``past`` how what the model wrote does.
    """
    body = entry.op.body

    if is_policy_call(entry):
        output = view.blobs.get(cast(str, body["output_blob"])).decode("utf-8")

        if past is PastOutput.AS_WRITTEN:
            return [output]

        output = outside_thinking(output).strip()

        return [output] if output else []

    if entry.op.type is OpType.SOURCE_FETCHED:
        return [f"Document {body['url']}", shown(document_text(view, cast(str, body["raw_blob"])))]

    lines = _LINES.get(entry.op.type)

    return [] if lines is None else lines(body, names)


# What an op adds to the account of its step, when that takes no more than its body and the symbols.
_LINES: dict[OpType, Callable[[_Body, dict[str, str]], list[str]]] = {
    OpType.QUERY_ISSUED: lambda body, names: [f"Search: {body['text']}"],
    OpType.QUERY_RETURNED: lambda body, names: [] if body["results"] else ["No results."],
    OpType.CLAIM_NOTED: lambda body, names: [f"Noted {names[body['claim_id']]}: {body['text']}"],
    OpType.LINK_ANCHORED: lambda body, names: [f"Quote anchored for {names[body['claim_id']]}."],
    OpType.QUESTION_OPENED: lambda body, names: [f"Opened {names[body['question_id']]}: {body['text']}"],
    OpType.QUESTION_CLOSED: lambda body, names: [f"Closed {names[body['question_id']]} ({body['outcome']})."],
    OpType.PROPOSAL_REJECTED: lambda body, names: [_rejection(body)],
    OpType.STOP_VETOED: lambda body, names: [_veto(body)],
}


def document_text(view: TaskView, raw_blob: str) -> str:
    """Return the text that was extracted from ``raw_blob``."""
    text_blob = next(text for text, raw_blobs in view.state.texts.items() if raw_blob in raw_blobs)

    return view.blobs.get(text_blob).decode("utf-8")


def _rejection(body: _Body) -> str:
    detail = body.get("detail", {})
    shown = next((str(detail[key]) for key in ("quote", "reference", "url", "fragment", "query") if key in detail), "")
    suffix = f': "{shown}"' if shown else ""

    hint = _NEXT.get(str(body["reason_code"]))

    return f"Not accepted ({body['kind']}, {body['reason_code']}){suffix}" + (f" {hint}" if hint else "")


def _veto(body: _Body) -> str:
    reasons = [_WHY_NOT.get(reason, reason) for reason in body["reasons"]]

    return f"The answer was not accepted: {'; '.join(reasons)}."
