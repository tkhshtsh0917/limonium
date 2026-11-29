"""Ops and log entries: checked against the vocabulary on construction, encoded as canonical JSON.

An `Op` that exists is valid: its type, actor, cause and body were checked when it was built. An `Entry`
is an op at a position in a task's log. One entry has exactly one byte form, a line of canonical JSON.
"""

from .actors import actor_kind
from .errors import OpValidationError
from .fields import MAX_SCORE
from .lines import decode_entry, encode_entry, entry_line, parse_entry_line
from .model import Entry, Op, op_id

__all__ = [
    "Entry",
    "MAX_SCORE",
    "Op",
    "OpValidationError",
    "actor_kind",
    "decode_entry",
    "encode_entry",
    "entry_line",
    "op_id",
    "parse_entry_line",
]
