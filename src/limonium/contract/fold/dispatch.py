"""Which function checks, and which records, the ops of each type: gathered from the modules that hold them."""

from __future__ import annotations

from collections.abc import Callable

from ..ops import Entry, Op
from ..state import State
from ..vocabulary import OpType
from . import claims, control, evidence, judgments, questions, search

CHECKS: dict[OpType, Callable[[State, Op], None]] = {
    **evidence.CHECKS,
    **questions.CHECKS,
    **search.CHECKS,
    **claims.CHECKS,
    **judgments.CHECKS,
    **control.CHECKS,
}

RECORDS: dict[OpType, Callable[[State, Entry], None]] = {
    **evidence.RECORDS,
    **questions.RECORDS,
    **search.RECORDS,
    **claims.RECORDS,
    **judgments.RECORDS,
    **control.RECORDS,
}
