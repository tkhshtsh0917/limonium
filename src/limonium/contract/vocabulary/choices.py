"""The closed sets of words the vocabulary uses: the types of ops, the kinds of actors, and the values of fields that choose."""

from __future__ import annotations

from enum import StrEnum


class OpType(StrEnum):
    """What happened. Names are in the past tense: an op records a fact, it is not a command."""

    SOURCE_FETCHED = "SOURCE_FETCHED"
    TEXT_EXTRACTED = "TEXT_EXTRACTED"
    SOURCE_INVALIDATED = "SOURCE_INVALIDATED"

    QUESTION_OPENED = "QUESTION_OPENED"
    QUESTION_CLOSED = "QUESTION_CLOSED"
    QUERY_ISSUED = "QUERY_ISSUED"
    QUERY_RETURNED = "QUERY_RETURNED"
    DEAD_END_NOTED = "DEAD_END_NOTED"

    CLAIM_NOTED = "CLAIM_NOTED"
    LINK_ANCHORED = "LINK_ANCHORED"
    HYPOTHESIS_NOTED = "HYPOTHESIS_NOTED"
    CLAIM_RETRACTED = "CLAIM_RETRACTED"

    LINK_JUDGED = "LINK_JUDGED"
    CLAIMS_EQUATED = "CLAIMS_EQUATED"
    CLAIMS_DISTINGUISHED = "CLAIMS_DISTINGUISHED"
    EQUATION_REVOKED = "EQUATION_REVOKED"
    CONFLICT_RESOLVED = "CONFLICT_RESOLVED"

    TASK_OPENED = "TASK_OPENED"
    MODEL_CALLED = "MODEL_CALLED"
    VIEW_RENDERED = "VIEW_RENDERED"
    PROPOSAL_REJECTED = "PROPOSAL_REJECTED"
    STOP_REQUESTED = "STOP_REQUESTED"
    STOP_VETOED = "STOP_VETOED"
    ANSWER_COMMITTED = "ANSWER_COMMITTED"
    CHECKPOINTED = "CHECKPOINTED"
    RUN_RESUMED = "RUN_RESUMED"
    TASK_SEALED = "TASK_SEALED"

    LEAD_IMPORTED = "LEAD_IMPORTED"


class ActorKind(StrEnum):
    """Where an op originates. The kernel commits every op; the actor says whose statement it is."""

    KERNEL = "kernel"
    USER = "user"
    POLICY = "policy"
    JUDGE = "judge"
    TOOL = "tool"


class Outcome(StrEnum):
    """How a question was closed."""

    ANSWERED = "answered"
    ABANDONED = "abandoned"
    MERGED = "merged"


class Polarity(StrEnum):
    """What a quote was proposed to do to a claim."""

    SUPPORT = "support"
    REFUTE = "refute"


class Match(StrEnum):
    """How a quote was found in a text: byte for byte, or after normalizing both."""

    EXACT = "exact"
    NORMALIZED = "normalized"


class Verdict(StrEnum):
    """What a judge found a span to do to a claim."""

    ENTAILS = "entails"
    CONTRADICTS = "contradicts"
    NEUTRAL = "neutral"


class Origin(StrEnum):
    """Where a hypothesis comes from."""

    PARAMETRIC = "parametric"
    LEAD = "lead"
    INFERENCE = "inference"
