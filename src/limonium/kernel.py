"""The kernel: the single writer of a task's log.

Everything that changes a task goes through the kernel. It gives each op its position and its time,
checks it against the invariants of the log, appends it and advances the state. Models and tools never
write: what they state reaches the log only as an op the kernel has committed, and what a model
proposes in breach of an invariant is recorded as rejected, not raised.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace

from .contract import (
    CONTRACT_VERSION,
    DEFAULT_QUOTE_LIMITS,
    UNICODE_VERSION,
    CanonicalValue,
    Criteria,
    Entry,
    LogInvariantError,
    Op,
    OpType,
    OpValidationError,
    Polarity,
    QuoteLimits,
    QuoteRejected,
    State,
    advance,
    anchor_quote,
    begin,
    canonical_bytes,
    check,
    criteria_value,
    fold,
    has_fact,
    live_contents,
    live_site,
    state_hash,
)
from .extract import PlainText
from .ports import BlobStore, Clock, Extractor, Fetched, Log

KERNEL = "kernel"

# Reason codes of rejections that no invariant of the log names.
INVALID_OP = "invalid_op"
# The kind of a rejected proposal that is a quote, not an op.
QUOTE = "quote"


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


class Kernel:
    """The writer of one task's log, holding the state the log establishes.

    Build one with `open` for a new task or `resume` for a log that exists. `state` is the kernel's
    own state: read it, and change the task only through the kernel.
    """

    def __init__(self, state: State, ports: Ports, quote_limits: QuoteLimits) -> None:
        self._state = state
        self._ports = ports
        self._quote_limits = quote_limits
        self._step = state.step

    @classmethod
    def open(cls, spec: TaskSpec, ports: Ports, components: Mapping[str, str] | None = None) -> Kernel:
        """Open the task described by ``spec`` and record `TASK_OPENED` as the first entry of its log.

        ``components`` names the versions of whatever else shapes the task, such as a parser or a
        renderer; they are recorded next to the versions the kernel knows itself.
        """
        config = {"quote_limits": _limits_value(spec.quote_limits), "settings": spec.settings}
        body: dict[str, CanonicalValue] = {
            "question_text": spec.question_text,
            "config_hash": ports.blobs.put(canonical_bytes(config)),
            "seed": spec.seed,
            "criteria": criteria_value(spec.criteria),
            "versions": {
                **(components or {}),
                "contract": CONTRACT_VERSION,
                "unicode": UNICODE_VERSION,
                "extractor": ports.extractor.name,
            },
        }
        op = Op(type=OpType.TASK_OPENED, task=spec.task, step=0, actor=KERNEL, body=body)
        entry = Entry(seq=1, at=ports.clock.now_ms(), op=op)
        state = begin(entry)

        ports.log.append(entry)

        return cls(state, ports, spec.quote_limits)

    @classmethod
    def resume(cls, ports: Ports) -> Kernel:
        """Return a kernel for the task whose log ``ports`` holds.

        Raises:
            LogInvariantError: if the log is empty or breaks an invariant.
            BlobNotFound: if the task's configuration is not in the blob store.
        """
        state = fold(ports.log.entries())

        return cls(state, ports, quote_limits_of(state, ports.blobs))

    @property
    def state(self) -> State:
        """The state the log establishes so far."""
        return self._state

    @property
    def blobs(self) -> BlobStore:
        """The store that holds the task's blobs."""
        return self._ports.blobs

    @property
    def step(self) -> int:
        """The step that ops are currently recorded under."""
        return self._step

    def entries(self) -> Sequence[Entry]:
        """Return the task's log so far."""
        return self._ports.log.entries()

    def next_step(self) -> None:
        """Begin the next step: ops recorded from now on belong to it."""
        self._step += 1

    def fork(self) -> Kernel:
        """Return a kernel that continues from this point on its own.

        The fork has its own state and its own log, which starts with the entries so far. Blobs are
        immutable and stay shared. What either kernel records afterwards does not reach the other.
        """
        ports = replace(self._ports, log=self._ports.log.fork())
        fork = Kernel(self._state.copy(), ports, self._quote_limits)
        fork._step = self._step

        return fork

    def record(self, op_type: OpType, actor: str, body: Mapping[str, CanonicalValue]) -> None:
        """Commit an op under the current step. A fact the task already holds is left alone.

        Raises:
            OpValidationError: if the op does not satisfy the vocabulary.
            LogInvariantError: if the op may not be recorded at this point; nothing is recorded then.
        """
        op = Op(type=op_type, task=self._state.task, step=self._step, actor=actor, body=body)

        if has_fact(self._state, op):
            return

        check(self._state, op)

        entry = Entry(seq=self._state.seq + 1, at=self._ports.clock.now_ms(), op=op)

        # The log comes first: if appending fails, the state has not moved.
        self._ports.log.append(entry)
        advance(self._state, entry)

    def propose(self, op_type: OpType, actor: str, body: Mapping[str, CanonicalValue]) -> bool:
        """Commit an op that an actor proposes, or record why it was rejected.

        Returns whether the task now holds what was proposed.
        """
        try:
            self.record(op_type, actor, body)
        except LogInvariantError as error:
            self.reject(op_type.value, error.code.value, {"actor": actor, "body": body})
            return False
        except OpValidationError as error:
            self.reject(op_type.value, INVALID_OP, {"actor": actor, "message": str(error)})
            return False

        return True

    def record_source(self, fetched: Fetched) -> str:
        """Record what a tool fetched, extract its text, and return the text blob.

        A successful fetch whose content differs from what the URL served before invalidates the
        earlier content. A fetch that failed invalidates nothing.
        """
        extractor = self._ports.extractor
        raw_blob = self._ports.blobs.put(fetched.content)
        succeeded = 200 <= fetched.http_status < 300
        replaced = [blob for blob in live_contents(self._state, fetched.url) if blob != raw_blob and succeeded]
        fetched_at = self._ports.clock.now_ms() if fetched.fetched_at is None else fetched.fetched_at

        self.record(
            OpType.SOURCE_FETCHED,
            f"tool:{fetched.tool}",
            {
                "url": fetched.url,
                "site": fetched.site,
                "raw_blob": raw_blob,
                "http_status": fetched.http_status,
                "fetched_at": fetched_at,
                "wall_ms": fetched.wall_ms,
            },
        )

        for old_blob in replaced:
            body = {"url": fetched.url, "old_raw_blob": old_blob, "new_raw_blob": raw_blob}
            self.record(OpType.SOURCE_INVALIDATED, KERNEL, body)

        text_blob = self._ports.blobs.put(extractor.extract(fetched.content))
        self.record(
            OpType.TEXT_EXTRACTED, KERNEL, {"raw_blob": raw_blob, "text_blob": text_blob, "extractor": extractor.name}
        )

        return text_blob

    def anchor(self, claim_id: str, quote: str, polarity: Polarity) -> None:
        """Anchor ``quote`` to the claim, or record why it was rejected.

        The quote is searched in the texts that a source still serves, the most recent first.
        """
        texts = [
            (text_blob, self._ports.blobs.get(text_blob))
            for text_blob in reversed(self._state.texts)
            if live_site(self._state, text_blob) is not None
        ]

        try:
            anchor = anchor_quote(quote, texts, self._quote_limits)
        except QuoteRejected as error:
            self.reject(QUOTE, error.reason.value, {"claim_id": claim_id, "polarity": polarity.value, "quote": quote})
            return

        span = anchor.span
        body: dict[str, CanonicalValue] = {
            "claim_id": claim_id,
            "span": {"text_blob": span.text_blob, "start": span.start, "end": span.end},
            "polarity": polarity.value,
            "match": anchor.match.value,
            "n_candidates": anchor.n_candidates,
        }

        self.propose(OpType.LINK_ANCHORED, KERNEL, body)

    def checkpoint(self) -> None:
        """Record the hash of the current state, so a replay can be checked against it."""
        self.record(OpType.CHECKPOINTED, KERNEL, {"state_hash": state_hash(self._state)})

    def seal(self) -> None:
        """Close the log. Nothing can be recorded afterwards."""
        self.record(OpType.TASK_SEALED, KERNEL, {})

    def reject(self, kind: str, reason_code: str, detail: Mapping[str, CanonicalValue]) -> None:
        """Record that a proposal of ``kind`` was rejected, and why."""
        self.record(OpType.PROPOSAL_REJECTED, KERNEL, {"kind": kind, "reason_code": reason_code, "detail": detail})


def quote_limits_of(state: State, blobs: BlobStore) -> QuoteLimits:
    """Return the limits on quotes that the task of ``state`` was opened with.

    Raises:
        BlobNotFound: if the task's configuration is not in ``blobs``.
    """
    config = json.loads(blobs.get(state.opening.config_hash))

    return QuoteLimits(**config["quote_limits"])


def _limits_value(limits: QuoteLimits) -> dict[str, CanonicalValue]:
    return {"min_characters": limits.min_characters, "max_characters": limits.max_characters}
