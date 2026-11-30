"""What passes between an episode and its models, put on record: the context of a step, the call that answered it, and advice."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace

from ..calls import ADVICE, ADVISER, EXTRACTOR, JUDGE, POLICY, STATE_NOTES, WRITER, WRITTEN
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
    _record(kernel, POLICY, completion, blob_id(context.encode("utf-8")), output, completion.params)


def record_advice(kernel: Kernel, kind: str, adviser: str, advice: Advice) -> None:
    """Record what ``adviser`` said, as a call of a judge whose settings name the kind of advice and the adviser."""
    completion = advice.completion
    params = {**completion.params, ADVICE: kind, ADVISER: adviser}
    output = completion.text.encode("utf-8", errors="replace")

    _record(kernel, JUDGE, completion, kernel.blobs.put(advice.prompt.encode("utf-8")), output, params)


def record_notes(kernel: Kernel, writer: str, notes: Advice) -> None:
    """Record the notes ``writer`` wrote, as a call of an extractor whose settings say so."""
    completion = notes.completion
    params = {**completion.params, WRITTEN: STATE_NOTES, WRITER: writer}
    output = completion.text.encode("utf-8", errors="replace")

    _record(kernel, EXTRACTOR, completion, kernel.blobs.put(notes.prompt.encode("utf-8")), output, params)


def _record(
    kernel: Kernel,
    role: str,
    completion: Completion,
    input_blob: str,
    output: bytes,
    params: Mapping[str, CanonicalValue],
) -> None:
    """Record a call of a model. Its settings are stored as a blob, which their digest names."""
    body: dict[str, CanonicalValue] = {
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

    kernel.record(OpType.MODEL_CALLED, KERNEL, body)
