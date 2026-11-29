"""Folding a log into the state it establishes, one entry at a time."""

from __future__ import annotations

from collections.abc import Iterable

from ..criteria import criteria_from
from ..ops import Entry, Op, op_id
from ..state import (
    Opening,
    State,
)
from ..vocabulary import OpType, spec_of
from .access import _count, _text
from .dispatch import _CHECKS, _RECORDS
from .violations import LogInvariantError, Violation


def fold(entries: Iterable[Entry]) -> State:
    """Return the state that the log ``entries`` establishes.

    Raises:
        LogInvariantError: if the log is empty or an entry breaks an invariant.
    """
    remaining = iter(entries)

    try:
        state = begin(next(remaining))
    except StopIteration:
        raise LogInvariantError(Violation.EMPTY_LOG, "a log starts with TASK_OPENED") from None

    for entry in remaining:
        advance(state, entry)

    return state


def begin(entry: Entry) -> State:
    """Return the state of a task whose log holds only ``entry``.

    Raises:
        LogInvariantError: if ``entry`` is not `TASK_OPENED` at position 1.
    """
    op = entry.op

    if entry.seq != 1 or op.type is not OpType.TASK_OPENED:
        raise LogInvariantError(
            Violation.NOT_OPENED_FIRST, f"a log starts with TASK_OPENED at 1, got {op.type} at {entry.seq}"
        )

    opening = Opening(
        question_text=_text(op, "question_text"),
        config_hash=_text(op, "config_hash"),
        seed=_count(op, "seed"),
        criteria=criteria_from(op.body["criteria"]),
        versions=op.body["versions"],
        parent=op.body.get("parent"),
    )

    return State(task=op.task, opening=opening, seq=entry.seq, step=op.step)


def advance(state: State, entry: Entry) -> None:
    """Record ``entry`` in ``state``. A rejected entry leaves the state as it was.

    Raises:
        LogInvariantError: if the entry is not at the next position or its op breaks an invariant.
    """
    if entry.seq != state.seq + 1:
        raise LogInvariantError(Violation.SEQ_GAP, f"expected position {state.seq + 1}, got {entry.seq}")

    check(state, entry.op)

    record = _RECORDS.get(entry.op.type)

    if record is not None:
        record(state, entry)

    if spec_of(entry.op.type).identity is not None:
        state.facts.add(entry.op_id)

    state.seq = entry.seq
    state.step = entry.op.step


def check(state: State, op: Op) -> None:
    """Decide whether ``op`` may be recorded next in the task of ``state``.

    Raises:
        LogInvariantError: naming the invariant that ``op`` breaks.
    """
    if op.task != state.task:
        raise LogInvariantError(Violation.OTHER_TASK, f"the log of {state.task!r} cannot hold an op of {op.task!r}")

    if state.sealed:
        raise LogInvariantError(Violation.TASK_SEALED, "nothing is recorded after TASK_SEALED")

    if op.step < state.step:
        raise LogInvariantError(Violation.STEP_WENT_BACK, f"step {op.step} follows step {state.step}")

    if op.type is OpType.TASK_OPENED:
        raise LogInvariantError(Violation.OPENED_TWICE, "a task is opened once")

    if has_fact(state, op):
        raise LogInvariantError(Violation.DUPLICATE_FACT, f"this {op.type} is already recorded")

    check_op = _CHECKS.get(op.type)

    if check_op is not None:
        check_op(state, op)


def has_fact(state: State, op: Op) -> bool:
    """Tell whether ``op`` states a fact that ``state`` already holds. An event is never held."""
    if spec_of(op.type).identity is None:
        return False

    return op_id(op, state.seq + 1) in state.facts
