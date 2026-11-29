"""Checking and recording the ops that steer a task: stops, the answer, checkpoints, the seal and leads."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from ..ops import Entry, Op
from ..state import Answer, Lead, State, state_hash
from ..vocabulary import OpType, Origin
from .access import require_citable, text_of, texts_of
from .violations import LogInvariantError, Violation


def _record_stop_requested(state: State, entry: Entry) -> None:
    state.stops_requested += 1
    state.stop_pending = True


def _check_stop_vetoed(state: State, op: Op) -> None:
    if not state.stop_pending:
        raise LogInvariantError(Violation.NO_STOP_PENDING, "a veto answers a stop request")


def _record_stop_vetoed(state: State, entry: Entry) -> None:
    state.stops_vetoed += 1
    state.stop_pending = False


def _check_answer_committed(state: State, op: Op) -> None:
    if state.answer is not None:
        raise LogInvariantError(Violation.ALREADY_ANSWERED, "a task commits to one answer")

    require_citable(state, texts_of(op, "cited"))


def _record_answer_committed(state: State, entry: Entry) -> None:
    op = entry.op

    state.answer = Answer(answer_blob=text_of(op, "answer_blob"), seq=entry.seq, cited=texts_of(op, "cited"))
    state.stop_pending = False


def _check_checkpointed(state: State, op: Op) -> None:
    if text_of(op, "state_hash") != state_hash(state):
        raise LogInvariantError(
            Violation.CHECKPOINT_MISMATCH, f"the state before the checkpoint hashes to {state_hash(state)}"
        )


def _record_task_sealed(state: State, entry: Entry) -> None:
    state.sealed = True


def _check_lead_imported(state: State, op: Op) -> None:
    hypothesis = state.hypotheses.get(text_of(op, "hyp_id"))

    if text_of(op, "from_task") == state.task:
        raise LogInvariantError(Violation.OWN_TASK_LEAD, "a lead comes from another task")

    if hypothesis is None:
        raise LogInvariantError(Violation.UNKNOWN_HYPOTHESIS, f"no hypothesis {text_of(op, 'hyp_id')} has been noted")

    if hypothesis.origin != Origin.LEAD:
        raise LogInvariantError(
            Violation.NOT_A_LEAD, f"the hypothesis {text_of(op, 'hyp_id')} is {hypothesis.origin}, not a lead"
        )


def _record_lead_imported(state: State, entry: Entry) -> None:
    op = entry.op
    hyp_id = text_of(op, "hyp_id")
    hypothesis = state.hypotheses[hyp_id]
    lead = Lead(from_task=text_of(op, "from_task"), claim_id=text_of(op, "claim_id"), seq=entry.seq)

    state.hypotheses[hyp_id] = replace(hypothesis, leads=(*hypothesis.leads, lead))


# Which function checks, and which records, each of the ops this module is about.
CHECKS: dict[OpType, Callable[[State, Op], None]] = {
    OpType.STOP_VETOED: _check_stop_vetoed,
    OpType.ANSWER_COMMITTED: _check_answer_committed,
    OpType.CHECKPOINTED: _check_checkpointed,
    OpType.LEAD_IMPORTED: _check_lead_imported,
}

RECORDS: dict[OpType, Callable[[State, Entry], None]] = {
    OpType.STOP_REQUESTED: _record_stop_requested,
    OpType.STOP_VETOED: _record_stop_vetoed,
    OpType.ANSWER_COMMITTED: _record_answer_committed,
    OpType.TASK_SEALED: _record_task_sealed,
    OpType.LEAD_IMPORTED: _record_lead_imported,
}
