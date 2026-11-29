"""Which function checks, and which records, the ops of each type."""

from __future__ import annotations

from collections.abc import Callable

from ..ops import Entry, Op
from ..state import (
    Relation,
    State,
)
from ..vocabulary import OpType
from .claims import (
    _check_claim_noted,
    _check_claim_retracted,
    _check_link_anchored,
    _record_claim_noted,
    _record_claim_retracted,
    _record_hypothesis_noted,
    _record_link_anchored,
)
from .control import (
    _check_answer_committed,
    _check_checkpointed,
    _check_lead_imported,
    _check_stop_vetoed,
    _record_answer_committed,
    _record_lead_imported,
    _record_stop_requested,
    _record_stop_vetoed,
    _record_task_sealed,
)
from .evidence import (
    _check_source_fetched,
    _check_source_invalidated,
    _check_text_extracted,
    _record_source_fetched,
    _record_source_invalidated,
    _record_text_extracted,
)
from .judgments import (
    _check_conflict_resolved,
    _check_equation_revoked,
    _check_link_judged,
    _check_pair,
    _record_conflict_resolved,
    _record_equation_revoked,
    _record_link_judged,
    _record_pair_judgment,
)
from .search import (
    _check_dead_end_noted,
    _check_query_issued,
    _check_query_returned,
    _check_question_closed,
    _check_question_opened,
    _record_dead_end_noted,
    _record_query_issued,
    _record_query_returned,
    _record_question_closed,
    _record_question_opened,
)

_CHECKS: dict[OpType, Callable[[State, Op], None]] = {
    OpType.SOURCE_FETCHED: _check_source_fetched,
    OpType.TEXT_EXTRACTED: _check_text_extracted,
    OpType.SOURCE_INVALIDATED: _check_source_invalidated,
    OpType.QUESTION_OPENED: _check_question_opened,
    OpType.QUESTION_CLOSED: _check_question_closed,
    OpType.QUERY_ISSUED: _check_query_issued,
    OpType.QUERY_RETURNED: _check_query_returned,
    OpType.DEAD_END_NOTED: _check_dead_end_noted,
    OpType.CLAIM_NOTED: _check_claim_noted,
    OpType.LINK_ANCHORED: _check_link_anchored,
    OpType.CLAIM_RETRACTED: _check_claim_retracted,
    OpType.LINK_JUDGED: _check_link_judged,
    OpType.CLAIMS_EQUATED: _check_pair,
    OpType.CLAIMS_DISTINGUISHED: _check_pair,
    OpType.EQUATION_REVOKED: _check_equation_revoked,
    OpType.CONFLICT_RESOLVED: _check_conflict_resolved,
    OpType.STOP_VETOED: _check_stop_vetoed,
    OpType.ANSWER_COMMITTED: _check_answer_committed,
    OpType.CHECKPOINTED: _check_checkpointed,
    OpType.LEAD_IMPORTED: _check_lead_imported,
}


# Ops without an entry here leave no trace in the state beyond their position: they are accounted
# for from the log itself.
_RECORDS: dict[OpType, Callable[[State, Entry], None]] = {
    OpType.SOURCE_FETCHED: _record_source_fetched,
    OpType.TEXT_EXTRACTED: _record_text_extracted,
    OpType.SOURCE_INVALIDATED: _record_source_invalidated,
    OpType.QUESTION_OPENED: _record_question_opened,
    OpType.QUESTION_CLOSED: _record_question_closed,
    OpType.QUERY_ISSUED: _record_query_issued,
    OpType.QUERY_RETURNED: _record_query_returned,
    OpType.DEAD_END_NOTED: _record_dead_end_noted,
    OpType.CLAIM_NOTED: _record_claim_noted,
    OpType.LINK_ANCHORED: _record_link_anchored,
    OpType.HYPOTHESIS_NOTED: _record_hypothesis_noted,
    OpType.CLAIM_RETRACTED: _record_claim_retracted,
    OpType.LINK_JUDGED: _record_link_judged,
    OpType.CLAIMS_EQUATED: _record_pair_judgment(Relation.EQUATED),
    OpType.CLAIMS_DISTINGUISHED: _record_pair_judgment(Relation.DISTINGUISHED),
    OpType.EQUATION_REVOKED: _record_equation_revoked,
    OpType.CONFLICT_RESOLVED: _record_conflict_resolved,
    OpType.STOP_REQUESTED: _record_stop_requested,
    OpType.STOP_VETOED: _record_stop_vetoed,
    OpType.ANSWER_COMMITTED: _record_answer_committed,
    OpType.TASK_SEALED: _record_task_sealed,
    OpType.LEAD_IMPORTED: _record_lead_imported,
}
