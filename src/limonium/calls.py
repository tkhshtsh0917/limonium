"""Model calls in a log: telling the calls of the policy model from all others."""

from __future__ import annotations

from .contract import Entry, OpType

# The role of the model that carries a task forward. Judges and other helpers are called under other roles.
POLICY = "policy"


def is_policy_call(entry: Entry) -> bool:
    """Tell whether ``entry`` records a call of the policy model."""
    return entry.op.type is OpType.MODEL_CALLED and entry.op.body["role"] == POLICY
