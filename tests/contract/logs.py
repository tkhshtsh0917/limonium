"""A log under construction: each method records one op and returns what later ops refer to.

The log holds its state and advances it with every op, so an op that breaks an invariant fails where
it is recorded and leaves no entry behind.
"""

from __future__ import annotations

from op_examples import JUDGE, KERNEL, POLICY, TASK, TOOL_ACTOR, digest

from limonium.contract import (
    CanonicalValue,
    Entry,
    LogInvariantError,
    Op,
    OpType,
    Span,
    State,
    advance,
    begin,
    blob_id,
    hypothesis_id,
    keyed_claim_id,
    query_id,
    question_id,
    span_id,
    state_hash,
    text_claim_id,
)

AT = 1764403200000
SEARCH = "search"
QUOTE_LENGTH = 10


class Log:
    """A valid log that grows one op at a time, with the state it establishes."""

    def __init__(self, *, required_tier: int = 0, min_sources: int = 1, task: str = TASK) -> None:
        self.task = task
        self.step = 0
        self._next_quote_start = 0

        opening = self.entry(
            OpType.TASK_OPENED,
            KERNEL,
            {
                "question_text": "Who founded the company?",
                "config_hash": digest("d"),
                "seed": 42,
                "criteria": {"required_tier": required_tier, "min_sources": min_sources},
                "versions": {"contract": 0},
            },
        )

        self.entries = [opening]
        self.state = begin(opening)
        self.rejected: Entry | None = None

    def entry(self, op_type: OpType, actor: str, body: dict[str, CanonicalValue]) -> Entry:
        """Build the entry that would come next, without recording it."""
        seq = len(getattr(self, "entries", [])) + 1
        op = Op(type=op_type, task=self.task, step=self.step, actor=actor, body=body)

        return Entry(seq=seq, at=AT + seq, op=op)

    def record(self, op_type: OpType, actor: str, body: dict[str, CanonicalValue]) -> Entry:
        entry = self.entry(op_type, actor, body)

        self.attempt(entry)

        return entry

    def attempt(self, entry: Entry) -> None:
        """Record ``entry``, or keep it as the rejected entry when it breaks an invariant."""
        try:
            advance(self.state, entry)
        except LogInvariantError:
            self.rejected = entry
            raise

        self.entries.append(entry)

    def next_step(self) -> None:
        self.step += 1

    def fetch(self, url: str, content: str, *, site: str = "example.org") -> str:
        """Record that ``url`` served ``content``, and return the raw blob."""
        raw_blob = blob_id(content.encode())
        body: dict[str, CanonicalValue] = {
            "url": url,
            "site": site,
            "raw_blob": raw_blob,
            "http_status": 200,
            "fetched_at": AT,
            "wall_ms": 5,
        }

        self.record(OpType.SOURCE_FETCHED, TOOL_ACTOR, body)

        return raw_blob

    def extract(self, raw_blob: str) -> str:
        """Record the text extracted from ``raw_blob``, and return the text blob."""
        text_blob = blob_id(f"text of {raw_blob}".encode())

        self.record(
            OpType.TEXT_EXTRACTED, KERNEL, {"raw_blob": raw_blob, "text_blob": text_blob, "extractor": "plain@1"}
        )

        return text_blob

    def document(self, url: str, content: str, *, site: str = "example.org") -> str:
        """Fetch ``url`` and extract its text; return the text blob."""
        return self.extract(self.fetch(url, content, site=site))

    def invalidate(self, url: str, old_content: str, new_content: str) -> None:
        body: dict[str, CanonicalValue] = {
            "url": url,
            "old_raw_blob": blob_id(old_content.encode()),
            "new_raw_blob": blob_id(new_content.encode()),
        }

        self.record(OpType.SOURCE_INVALIDATED, KERNEL, body)

    def question(self, text: str, *, parent: str | None = None) -> str:
        identifier = question_id(self.task, text)
        body: dict[str, CanonicalValue] = {"question_id": identifier, "text": text}

        if parent is not None:
            body["parent"] = parent

        self.record(OpType.QUESTION_OPENED, POLICY, body)

        return identifier

    def close(self, question: str, outcome: str = "answered", *, by_claims: list[str] | None = None) -> None:
        body: dict[str, CanonicalValue] = {"question_id": question, "outcome": outcome}

        if by_claims is not None:
            body["by_claims"] = sorted(by_claims)

        self.record(OpType.QUESTION_CLOSED, POLICY, body)

    def issue(self, text: str, *, for_question: str | None = None) -> str:
        identifier = query_id(SEARCH, text)
        body: dict[str, CanonicalValue] = {"query_id": identifier, "text": text, "tool": SEARCH}

        if for_question is not None:
            body["for_question"] = for_question

        self.record(OpType.QUERY_ISSUED, POLICY, body)

        return identifier

    def results(self, query: str, *urls: str) -> None:
        body: dict[str, CanonicalValue] = {"query_id": query, "results": [{"url": url} for url in urls], "wall_ms": 7}

        self.record(OpType.QUERY_RETURNED, KERNEL, body)

    def dead_end(self, target: str) -> None:
        self.record(OpType.DEAD_END_NOTED, POLICY, {"target": target, "reason_text": "Nothing new."})

    def claim(self, text: str, *, for_question: str | None = None, key: CanonicalValue = None) -> str:
        identifier = text_claim_id(self.task, text) if key is None else keyed_claim_id(self.task, key)
        body: dict[str, CanonicalValue] = {"claim_id": identifier, "text": text}

        if key is not None:
            body["key"] = key

        if for_question is not None:
            body["for_question"] = for_question

        self.record(OpType.CLAIM_NOTED, POLICY, body)

        return identifier

    def anchor(self, claim: str, text_blob: str, polarity: str = "support") -> str:
        """Anchor a fresh quote from ``text_blob`` to ``claim``, and return the span's identifier."""
        start = self._next_quote_start
        span = Span(text_blob, start, start + QUOTE_LENGTH)
        body: dict[str, CanonicalValue] = {
            "claim_id": claim,
            "span": {"text_blob": text_blob, "start": span.start, "end": span.end},
            "polarity": polarity,
            "match": "exact",
            "n_candidates": 1,
        }

        self.record(OpType.LINK_ANCHORED, KERNEL, body)
        self._next_quote_start += QUOTE_LENGTH

        return span_id(span)

    def judge(self, claim: str, span: str, verdict: str, *, tier: int = 1) -> None:
        body: dict[str, CanonicalValue] = {
            "claim_id": claim,
            "span_id": span,
            "verdict": verdict,
            "score": 9000,
            "tier": tier,
        }

        self.record(OpType.LINK_JUDGED, JUDGE, body)

    def retract(self, claim: str) -> None:
        self.record(OpType.CLAIM_RETRACTED, POLICY, {"claim_id": claim, "reason_text": "Withdrawn."})

    def equate(self, one: str, other: str, *, tier: int = 1) -> None:
        self.record(OpType.CLAIMS_EQUATED, JUDGE, {**_pair(one, other), "score": 9500, "tier": tier})

    def distinguish(self, one: str, other: str, *, tier: int = 1) -> None:
        self.record(OpType.CLAIMS_DISTINGUISHED, JUDGE, {**_pair(one, other), "score": 500, "tier": tier})

    def revoke(self, one: str, other: str) -> None:
        self.record(OpType.EQUATION_REVOKED, JUDGE, {**_pair(one, other), "reason_text": "Not the same."})

    def resolve(self, claims: list[str], *, kept: list[str]) -> None:
        body: dict[str, CanonicalValue] = {"claims": sorted(claims), "kept": sorted(kept), "rationale_text": "Decided."}

        self.record(OpType.CONFLICT_RESOLVED, JUDGE, body)

    def hypothesis(self, text: str, origin: str = "lead") -> str:
        identifier = hypothesis_id(self.task, text)

        self.record(OpType.HYPOTHESIS_NOTED, POLICY, {"hyp_id": identifier, "text": text, "origin": origin})

        return identifier

    def lead(self, hypothesis: str, *, from_task: str = "task-0") -> None:
        body: dict[str, CanonicalValue] = {"from_task": from_task, "claim_id": digest("4"), "hyp_id": hypothesis}

        self.record(OpType.LEAD_IMPORTED, KERNEL, body)

    def request_stop(self) -> None:
        self.record(OpType.STOP_REQUESTED, POLICY, {})

    def veto(self) -> None:
        self.record(OpType.STOP_VETOED, KERNEL, {"reasons": ["required_open"]})

    def answer(self, *cited: str) -> None:
        self.record(OpType.ANSWER_COMMITTED, KERNEL, {"answer_blob": digest("2"), "cited": sorted(cited)})

    def checkpoint(self) -> None:
        self.record(OpType.CHECKPOINTED, KERNEL, {"state_hash": state_hash(self.state)})

    def resume(self) -> None:
        self.record(OpType.RUN_RESUMED, KERNEL, {})

    def seal(self) -> None:
        self.record(OpType.TASK_SEALED, KERNEL, {})


def _pair(one: str, other: str) -> dict[str, CanonicalValue]:
    a, b = sorted([one, other])

    return {"a": a, "b": b}


def snapshot(state: State) -> str:
    """The hash of ``state``, to compare states without listing their parts."""
    return state_hash(state)
