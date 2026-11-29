"""Which function checks, and which records, the ops of each type."""

from __future__ import annotations

from collections.abc import Callable

from ..ops import Entry, Op
from ..state import Relation, State
from ..vocabulary import OpType
from .claims import (
    check_claim_noted,
    check_claim_retracted,
    check_link_anchored,
    record_claim_noted,
    record_claim_retracted,
    record_hypothesis_noted,
    record_link_anchored,
)
from .control import (
    check_answer_committed,
    check_checkpointed,
    check_lead_imported,
    check_stop_vetoed,
    record_answer_committed,
    record_lead_imported,
    record_stop_requested,
    record_stop_vetoed,
    record_task_sealed,
)
from .evidence import (
    check_source_fetched,
    check_source_invalidated,
    check_text_extracted,
    record_source_fetched,
    record_source_invalidated,
    record_text_extracted,
)
from .judgments import (
    check_conflict_resolved,
    check_equation_revoked,
    check_link_judged,
    check_pair,
    record_conflict_resolved,
    record_equation_revoked,
    record_link_judged,
    record_pair_judgment,
)
from .search import (
    check_dead_end_noted,
    check_query_issued,
    check_query_returned,
    check_question_closed,
    check_question_opened,
    record_dead_end_noted,
    record_query_issued,
    record_query_returned,
    record_question_closed,
    record_question_opened,
)

CHECKS: dict[OpType, Callable[[State, Op], None]] = {
    OpType.SOURCE_FETCHED: check_source_fetched,
    OpType.TEXT_EXTRACTED: check_text_extracted,
    OpType.SOURCE_INVALIDATED: check_source_invalidated,
    OpType.QUESTION_OPENED: check_question_opened,
    OpType.QUESTION_CLOSED: check_question_closed,
    OpType.QUERY_ISSUED: check_query_issued,
    OpType.QUERY_RETURNED: check_query_returned,
    OpType.DEAD_END_NOTED: check_dead_end_noted,
    OpType.CLAIM_NOTED: check_claim_noted,
    OpType.LINK_ANCHORED: check_link_anchored,
    OpType.CLAIM_RETRACTED: check_claim_retracted,
    OpType.LINK_JUDGED: check_link_judged,
    OpType.CLAIMS_EQUATED: check_pair,
    OpType.CLAIMS_DISTINGUISHED: check_pair,
    OpType.EQUATION_REVOKED: check_equation_revoked,
    OpType.CONFLICT_RESOLVED: check_conflict_resolved,
    OpType.STOP_VETOED: check_stop_vetoed,
    OpType.ANSWER_COMMITTED: check_answer_committed,
    OpType.CHECKPOINTED: check_checkpointed,
    OpType.LEAD_IMPORTED: check_lead_imported,
}

# Ops without an entry here leave no trace in the state beyond their position: they are accounted
# for from the log itself.
RECORDS: dict[OpType, Callable[[State, Entry], None]] = {
    OpType.SOURCE_FETCHED: record_source_fetched,
    OpType.TEXT_EXTRACTED: record_text_extracted,
    OpType.SOURCE_INVALIDATED: record_source_invalidated,
    OpType.QUESTION_OPENED: record_question_opened,
    OpType.QUESTION_CLOSED: record_question_closed,
    OpType.QUERY_ISSUED: record_query_issued,
    OpType.QUERY_RETURNED: record_query_returned,
    OpType.DEAD_END_NOTED: record_dead_end_noted,
    OpType.CLAIM_NOTED: record_claim_noted,
    OpType.LINK_ANCHORED: record_link_anchored,
    OpType.HYPOTHESIS_NOTED: record_hypothesis_noted,
    OpType.CLAIM_RETRACTED: record_claim_retracted,
    OpType.LINK_JUDGED: record_link_judged,
    OpType.CLAIMS_EQUATED: record_pair_judgment(Relation.EQUATED),
    OpType.CLAIMS_DISTINGUISHED: record_pair_judgment(Relation.DISTINGUISHED),
    OpType.EQUATION_REVOKED: record_equation_revoked,
    OpType.CONFLICT_RESOLVED: record_conflict_resolved,
    OpType.STOP_REQUESTED: record_stop_requested,
    OpType.STOP_VETOED: record_stop_vetoed,
    OpType.ANSWER_COMMITTED: record_answer_committed,
    OpType.TASK_SEALED: record_task_sealed,
    OpType.LEAD_IMPORTED: record_lead_imported,
}
