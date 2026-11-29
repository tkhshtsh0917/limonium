"""What a kernel is given: where it keeps a task, and what a task is opened with."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from ..contract import (
    DEFAULT_QUOTE_LIMITS,
    CanonicalValue,
    Criteria,
    QuoteLimits,
)
from ..extract import PlainText
from ..ports import BlobStore, Clock, Extractor, Log


@dataclass(frozen=True, slots=True)
class Ports:
    """Where a kernel keeps its log and blobs, how it tells the time, and how it extracts text."""

    log: Log
    blobs: BlobStore
    clock: Clock
    extractor: Extractor = field(default_factory=PlainText)


@dataclass(frozen=True, slots=True)
class TaskSpec:
    """What a task is opened with.

    `criteria` decides when a claim may be cited. `quote_limits` bounds the quotes that are anchored.
    `settings` holds whatever else the caller wants on record; it is stored and never interpreted.
    `parts` are questions an answer has to settle. The kernel does not open them: whoever carries
    the task forward does, as parts of the task's question.
    """

    task: str
    question_text: str
    criteria: Criteria
    seed: int = 42
    quote_limits: QuoteLimits = DEFAULT_QUOTE_LIMITS
    settings: Mapping[str, CanonicalValue] = field(default_factory=dict)
    parts: Sequence[str] = ()
