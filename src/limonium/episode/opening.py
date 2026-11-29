"""Opening the task of an episode: the limits of the harness go on record, and the questions are opened."""

from __future__ import annotations

from dataclasses import replace

from ..contract import CanonicalValue, OpType, question_id
from ..kernel import KERNEL, Kernel, Ports, TaskSpec
from ..parse import PARSER
from .harness import Harness
from .names import HARNESS


def open_task(spec: TaskSpec, ports: Ports, harness: Harness) -> Kernel:
    """Open a task and its questions: the question of the task itself, and under it the parts of it."""
    limits: dict[str, CanonicalValue] = {
        "max_steps": harness.max_steps,
        "context_tokens": harness.context_tokens,
        "max_vetoes": harness.max_vetoes,
    }
    components = {"parser": PARSER, "renderer": harness.renderer.name, "exhaustion": harness.exhaustion.name}
    kernel = Kernel.open(replace(spec, settings={**spec.settings, HARNESS: limits}), ports, components)
    root = question_id(spec.task, spec.question_text)

    kernel.record(OpType.QUESTION_OPENED, KERNEL, {"question_id": root, "text": spec.question_text})

    for part in spec.parts:
        body = {"question_id": question_id(spec.task, part), "text": part, "parent": root}
        kernel.record(OpType.QUESTION_OPENED, KERNEL, body)

    return kernel
