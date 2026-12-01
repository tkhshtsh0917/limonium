"""The names of model calls in a log: the roles, the purposes helpers are called for, and who a call names."""

from __future__ import annotations

from typing import cast

from ..contract import Entry, OpType

# The role of the model that carries a task forward.
POLICY = "policy"
# The role of a model that decides nothing in the state: an adviser, a writer of notes, a scorer.
HELPER = "helper"

# The purposes this package calls helpers for. A caller names purposes of its own the same way.
STOP_ADVICE = "advice.stop"
SEARCH_ADVICE = "advice.search"
STATE_NOTES = "notes.state"
ADVICE = "advice."

# The purposes a caller cannot record a call of its own for: a replay tells the calls of this package by them.
RESERVED = frozenset({STOP_ADVICE, SEARCH_ADVICE, STATE_NOTES})

# What the recorded settings of a helper's call add: the name of the adviser or of the writer that was called,
# or of the helper a caller recorded a call of.
ADVISER = "adviser"
WRITER = "writer"
CALLED = "helper"
NAMED_BY = (ADVISER, WRITER, CALLED)


def is_policy_call(entry: Entry) -> bool:
    """Tell whether ``entry`` records a call of the policy model."""
    return entry.op.type is OpType.MODEL_CALLED and entry.op.body["role"] == POLICY


def is_helper_call(entry: Entry) -> bool:
    """Tell whether ``entry`` records a call of a helper."""
    return entry.op.type is OpType.MODEL_CALLED and entry.op.body["role"] == HELPER


def purpose_of(entry: Entry) -> str | None:
    """Return the purpose that the model call ``entry`` states, or None if it states none or is no model call."""
    if entry.op.type is not OpType.MODEL_CALLED:
        return None

    return cast("str | None", entry.op.body.get("purpose"))
