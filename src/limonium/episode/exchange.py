"""What passes between an episode and the model, put on record: the context of a step, and the call that answered it."""

from __future__ import annotations

from dataclasses import replace

from ..calls import POLICY
from ..contract import CanonicalValue, OpType, blob_id, digest_of
from ..kernel import KERNEL, Kernel
from ..ports import TaskView
from .harness import Completion, Harness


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
    body: dict[str, CanonicalValue] = {
        "role": POLICY,
        "model": completion.model,
        "params_hash": digest_of(completion.params),
        "input_blob": blob_id(context.encode("utf-8")),
        "output_blob": kernel.blobs.put(output),
        "tokens_in": completion.tokens_in,
        "tokens_cached": completion.tokens_cached,
        "tokens_out": completion.tokens_out,
        "wall_ms": completion.wall_ms,
    }

    kernel.record(OpType.MODEL_CALLED, KERNEL, body)
