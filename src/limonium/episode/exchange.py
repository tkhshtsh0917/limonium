"""What passes between an episode and its models, put on record: the context of a step, the call that answered it, and advice."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace

from ..calls import ADVISER, CALLED, HELPER, POLICY, RESERVED, STATE_NOTES, WRITER
from ..contract import CanonicalValue, OpType, blob_id, canonical_bytes
from ..kernel import KERNEL, Kernel
from ..ports import Advice, Completion, TaskView
from .harness import Harness


def render_context(kernel: Kernel, harness: Harness) -> tuple[str, frozenset[str]]:
    """Begin the next step and render its context. Return the text, and the questions it shows as running dry."""
    renderer, budget = harness.renderer, harness.context_tokens

    kernel.next_step()

    view = TaskView(kernel.state, kernel.entries(), kernel.blobs)
    exhausted = harness.exhaustion.exhausted(view, kernel.step, harness.max_steps)
    rendered = renderer.render(replace(view, exhausted=exhausted), budget)
    body: dict[str, CanonicalValue] = {
        "renderer": renderer.name,
        "view_hash": kernel.blobs.put(rendered.text.encode("utf-8")),
        "tokens_est": rendered.tokens,
        "budget": budget,
    }

    if rendered.memo is not None:
        body["memo"] = rendered.memo

    kernel.record(OpType.VIEW_RENDERED, KERNEL, body)

    return rendered.text, exhausted


def record_call(kernel: Kernel, completion: Completion, context: str, output: bytes) -> None:
    """Record that the policy model was called with ``context`` and returned ``output``."""
    body = _body(kernel, POLICY, completion, blob_id(context.encode("utf-8")), output, completion.params)

    kernel.record(OpType.MODEL_CALLED, KERNEL, body)


def record_advice(kernel: Kernel, kind: str, adviser: str, advice: Advice) -> None:
    """Record what ``adviser`` said, as a call of a helper for the purpose ``kind``."""
    _record_helper(kernel, kind, advice, {ADVISER: adviser})


def record_notes(kernel: Kernel, writer: str, notes: Advice) -> None:
    """Record the notes ``writer`` wrote, as a call of a helper for the purpose of notes on the state."""
    _record_helper(kernel, STATE_NOTES, notes, {WRITER: writer})


def record_outside(kernel: Kernel, purpose: str, name: str, said: Advice) -> None:
    """Record a call that the driver of the episode made of the helper ``name``, for a purpose of its own.

    Raises:
        ValueError: if ``purpose`` is one the harness records its own calls for.
    """
    if purpose in RESERVED:
        raise ValueError(f"{purpose} is a purpose of the harness itself")

    _record_helper(kernel, purpose, said, {CALLED: name})


def _record_helper(kernel: Kernel, purpose: str, said: Advice, called: Mapping[str, str]) -> None:
    """Record a call of a helper for ``purpose``. Its settings also name who was called, as ``called`` has it."""
    completion = said.completion
    output = completion.text.encode("utf-8", errors="replace")
    input_blob = kernel.blobs.put(said.prompt.encode("utf-8"))
    body = _body(kernel, HELPER, completion, input_blob, output, {**completion.params, **called})

    kernel.record(OpType.MODEL_CALLED, KERNEL, {**body, "purpose": purpose})


def _body(
    kernel: Kernel,
    role: str,
    completion: Completion,
    input_blob: str,
    output: bytes,
    params: Mapping[str, CanonicalValue],
) -> dict[str, CanonicalValue]:
    """Return the body of a model call. Its settings are stored as a blob, which their digest names."""
    return {
        "role": role,
        "model": completion.model,
        "params_hash": kernel.blobs.put(canonical_bytes(dict(params))),
        "input_blob": input_blob,
        "output_blob": kernel.blobs.put(output),
        "tokens_in": completion.tokens_in,
        "tokens_cached": completion.tokens_cached,
        "tokens_out": completion.tokens_out,
        "wall_ms": completion.wall_ms,
    }
