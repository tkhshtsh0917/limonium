"""The state of a task: the facts its log has established so far.

A state is what folding a log leaves behind. It holds no verdict of its own: whether a claim is
supported is derived from these facts and the task's criteria, in `derive`. The values inside the
tables are immutable, so a copy of a state shares them safely.
"""

from .claims import Claim, Hypothesis, Judgment, Lead, Link, PairJudgment, Relation, Resolution, Revocation
from .document import state_document, state_hash
from .search import Closure, DeadEnd, Issue, Query, Question, Return
from .state import State
from .task import Answer, Opening, Source

__all__ = [
    "Answer",
    "Claim",
    "Closure",
    "DeadEnd",
    "Hypothesis",
    "Issue",
    "Judgment",
    "Lead",
    "Link",
    "Opening",
    "PairJudgment",
    "Query",
    "Question",
    "Relation",
    "Resolution",
    "Return",
    "Revocation",
    "Source",
    "State",
    "state_document",
    "state_hash",
]
