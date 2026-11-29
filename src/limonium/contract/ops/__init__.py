"""Ops and log entries: checked against the vocabulary on construction, encoded as canonical JSON.

An `Op` that exists is valid: its type, actor, cause and body were checked when it was built. An `Entry`
is an op at a position in a task's log. One entry has exactly one byte form, a line of canonical JSON.
"""

from .actors import actor_kind
from .envelope import decode_entry, encode_entry
from .errors import OpValidationError
from .lines import entry_line, parse_entry_line
from .model import Entry, Op, op_id
from .values import MAX_SCORE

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
