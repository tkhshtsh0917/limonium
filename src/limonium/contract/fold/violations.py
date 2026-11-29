"""The invariants of a log, by name, and the error that names the one an entry breaks."""

from __future__ import annotations

from enum import StrEnum


class Violation(StrEnum):
    """The invariants of a log. Each names what an op must not do."""

    EMPTY_LOG = "empty_log"
    NOT_OPENED_FIRST = "not_opened_first"
    OPENED_TWICE = "opened_twice"
    SEQ_GAP = "seq_gap"
    OTHER_TASK = "other_task"
    STEP_WENT_BACK = "step_went_back"
    TASK_SEALED = "task_sealed"
    DUPLICATE_FACT = "duplicate_fact"
    UNKNOWN_SOURCE = "unknown_source"
    UNKNOWN_BLOB = "unknown_blob"
    UNKNOWN_QUESTION = "unknown_question"
    UNKNOWN_CLAIM = "unknown_claim"
    UNKNOWN_LINK = "unknown_link"
    UNKNOWN_TARGET = "unknown_target"
    UNKNOWN_HYPOTHESIS = "unknown_hypothesis"
    SITE_CHANGED = "site_changed"
    SOURCE_NOT_LIVE = "source_not_live"
    CLAIM_RETRACTED = "claim_retracted"
    QUESTION_SETTLED = "question_settled"
    CLAIMS_NOT_CITABLE = "claims_not_citable"
    NO_QUERY_PENDING = "no_query_pending"
    NOTHING_TO_REVOKE = "nothing_to_revoke"
    NOT_A_LEAD = "not_a_lead"
    OWN_TASK_LEAD = "own_task_lead"
    NO_STOP_PENDING = "no_stop_pending"
    ALREADY_ANSWERED = "already_answered"
    CHECKPOINT_MISMATCH = "checkpoint_mismatch"


class LogInvariantError(ValueError):
    """An op may not be recorded at this point of its task's log. `code` names the invariant."""

    def __init__(self, code: Violation, message: str) -> None:
        super().__init__(f"{code.value}: {message}")
        self.code = code
