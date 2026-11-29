"""The vocabulary of ops: what may be recorded, with which fields, and by whom.

The vocabulary is a table, not code. `vocabulary_document` renders it as a canonical value, so an
implementation in another language can read the same table, and a stored copy of that document guards
the contract against accidental change.
"""

from .choices import ActorKind, Match, OpType, Origin, Outcome, Polarity, Verdict
from .document import spec_of, vocabulary_document
from .spec import Field, FieldKind, OpSpec

__all__ = [
    "ActorKind",
    "Field",
    "FieldKind",
    "Match",
    "OpSpec",
    "OpType",
    "Origin",
    "Outcome",
    "Polarity",
    "Verdict",
    "spec_of",
    "vocabulary_document",
]
