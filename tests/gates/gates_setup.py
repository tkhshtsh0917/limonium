"""A task driven through the kernel, one step at a time: shared by the tests of the gates."""

from __future__ import annotations

from limonium import Fetched, Kernel, ManualClock, MemoryBlobStore, MemoryLog, Ports, TaskSpec, TaskView
from limonium.contract import (
    CanonicalValue,
    Criteria,
    OpType,
    Polarity,
    digest_of,
    query_id,
    question_id,
    text_claim_id,
)
from limonium.gates import NoDetection, RateDetection, WindowDetection

TASK = "task-1"
POLICY = "policy:model@1"
ROOT = "Who founded the company?"
PART = "When was it founded?"
OTHER_PART = "Where is it now?"


class Task:
    """A task driven by hand: each method records what one act of a model would."""

    def __init__(self, *parts: str, min_sources: int = 1) -> None:
        ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock())
        self.kernel = Kernel.open(TaskSpec(TASK, ROOT, Criteria(0, min_sources)), ports)
        self.blobs = ports.blobs
        self.root = self.question(ROOT)
        self.parts = [self.question(part, parent=self.root) for part in parts]
        self._made = 0

    def question(self, text: str, *, parent: str | None = None) -> str:
        body: dict[str, CanonicalValue] = {"question_id": question_id(TASK, text), "text": text}

        if parent is not None:
            body["parent"] = parent

        self.kernel.record(OpType.QUESTION_OPENED, POLICY, body)

        return question_id(TASK, text)

    def step(self, tokens: int = 10) -> None:
        """Begin a step with a model call that costs ten times ``tokens``: nothing of its context is cached."""
        self.kernel.next_step()
        context = (chr(ord("a") + self.kernel.step % 26) * (4 * tokens)).encode()
        body: dict[str, CanonicalValue] = {
            "role": "policy",
            "model": "model@1",
            "params_hash": digest_of({}),
            "input_blob": self.blobs.put(context),
            "output_blob": self.blobs.put(b""),
            "tokens_in": 0,
            "tokens_cached": 0,
            "tokens_out": 0,
            "wall_ms": 0,
        }

        self.kernel.record(OpType.MODEL_CALLED, "kernel", body)

    def search(self, question: str | None = None, *, new: bool = True, text: str | None = None) -> None:
        """Search for ``question``. The search returns a page new to the task, or nothing."""
        self._made += 1
        text = text or f"query {self._made}"
        query = query_id("corpus@1", text)
        body: dict[str, CanonicalValue] = {"query_id": query, "text": text, "tool": "corpus@1"}
        results: list[CanonicalValue] = []

        if question is not None:
            body["for_question"] = question

        self.kernel.record(OpType.QUERY_ISSUED, POLICY, body)

        if new:
            page = Fetched("corpus@1", f"https://example.org/{self._made}", f"site-{self._made}.example", self._page())
            self.kernel.record_source(page)
            results.append({"url": page.url, "raw_blob": self.blobs.put(page.content)})

        self.kernel.record(OpType.QUERY_RETURNED, "kernel", {"query_id": query, "results": results, "wall_ms": 0})

    def find(self, question: str | None = None, polarity: Polarity = Polarity.SUPPORT) -> str:
        """Note a claim for ``question`` and anchor a quote from a page of its own to it."""
        self._made += 1
        self.kernel.record_source(
            Fetched("corpus@1", f"https://example.org/{self._made}", f"site-{self._made}.example", self._page())
        )
        claim = self.note(f"Fact number {self._made} holds.", question)
        self.kernel.anchor(claim, f"fact number {self._made} holds", polarity)

        return claim

    def note(self, text: str, question: str | None = None) -> str:
        body: dict[str, CanonicalValue] = {"claim_id": text_claim_id(TASK, text), "text": text}

        if question is not None:
            body["for_question"] = question

        self.kernel.record(OpType.CLAIM_NOTED, POLICY, body)

        return text_claim_id(TASK, text)

    def close(self, question: str, *claims: str) -> None:
        body: dict[str, CanonicalValue] = {"question_id": question, "outcome": "answered" if claims else "abandoned"}

        if claims:
            body["by_claims"] = sorted(claims)

        self.kernel.record(OpType.QUESTION_CLOSED, POLICY, body)

    def retract(self, claim: str) -> None:
        self.kernel.record(OpType.CLAIM_RETRACTED, POLICY, {"claim_id": claim, "reason_text": "Withdrawn."})

    def exhausted(self, detector: RateDetection | WindowDetection | NoDetection, *, max_steps: int = 100) -> set[str]:
        """Ask ``detector`` as the next step begins."""
        view = TaskView(self.kernel.state, self.kernel.entries(), self.blobs)

        return set(detector.exhausted(view, self.kernel.step + 1, max_steps))

    def _page(self) -> bytes:
        return f"Page {self._made} says that fact number {self._made} holds.".encode()
