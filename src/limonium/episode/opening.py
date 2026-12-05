"""Opening the task of an episode: the limits of the harness go on record, and the questions are opened."""

from __future__ import annotations

from dataclasses import replace

from ..calls import SEARCH_ADVICE, STOP_ADVICE
from ..contract import CanonicalValue, OpType, question_id
from ..kernel import KERNEL, Kernel, Ports, TaskSpec
from ..parse import PARSER
from ..ports import SearchAdviser, StopAdviser
from .harness import Harness, QuoteRepeats, Repeats
from .names import ADVISERS, HARNESS, QUOTE_REPEATS, REPEATS, STATE_WRITER


def open_task(spec: TaskSpec, ports: Ports, harness: Harness) -> Kernel:
    """Open a task and its questions: the question of the task itself, and under it the parts of it."""
    limits: dict[str, CanonicalValue] = {
        "max_steps": harness.max_steps,
        "context_tokens": harness.context_tokens,
        "max_vetoes": harness.max_vetoes,
    }
    advisers = {kind: adviser.name for kind, adviser in _advisers(harness).items()}

    if advisers:
        # Only a harness with advisers says so, so that the settings of one without stay as they were.
        limits[ADVISERS] = advisers

    if harness.state_writer is not None:
        limits[STATE_WRITER] = harness.state_writer.name

    if harness.repeats is not Repeats.CARRIED_OUT:
        limits[REPEATS] = harness.repeats.value

    if harness.quote_repeats is not QuoteRepeats.SAME_REASON:
        limits[QUOTE_REPEATS] = harness.quote_repeats.value

    components = {"parser": PARSER, "renderer": harness.renderer.name, "exhaustion": harness.exhaustion.name}
    kernel = Kernel.open(replace(spec, settings={**spec.settings, HARNESS: limits}), ports, components)
    root = question_id(spec.task, spec.question_text)

    kernel.record(OpType.QUESTION_OPENED, KERNEL, {"question_id": root, "text": spec.question_text})

    for part in spec.parts:
        body = {"question_id": question_id(spec.task, part), "text": part, "parent": root}
        kernel.record(OpType.QUESTION_OPENED, KERNEL, body)

    return kernel


def _advisers(harness: Harness) -> dict[str, StopAdviser | SearchAdviser]:
    """Return the advisers of ``harness`` by the kind of advice they give."""
    given = {STOP_ADVICE: harness.advisers.stop, SEARCH_ADVICE: harness.advisers.search}

    return {kind: adviser for kind, adviser in given.items() if adviser is not None}
