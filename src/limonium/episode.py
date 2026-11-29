"""An episode: one task carried forward step by step.

The episode stands between a model and the kernel. It renders the context, takes the model's output
as text, reads the proposals in it, and passes each to the kernel, calling tools where a proposal asks
for one. It never calls a model: whoever drives the episode does, so that a training loop keeps
control of generation.

Rewards are not returned from a step. They are computed from the log afterwards.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from functools import singledispatchmethod

from .calls import POLICY
from .contract import (
    CanonicalValue,
    LogInvariantError,
    OpType,
    Origin,
    Outcome,
    blob_id,
    citable_claims,
    digest_of,
    hypothesis_id,
    query_id,
    question_id,
    text_claim_id,
)
from .gates import CITED_NOT_CITABLE, UNKNOWN_REFERENCE, RateDetection, objections
from .kernel import KERNEL, Kernel, Ports, TaskSpec
from .parse import (
    PARSER,
    Answer,
    Close,
    DeadEnd,
    Guess,
    NewQuestion,
    Note,
    Open,
    Proposal,
    Retract,
    Search,
    Unparsed,
    parse,
)
from .ports import Clock, Exhaustion, FetchTool, Renderer, SearchTool, SourceNotFound, TaskView
from .symbols import Symbols

# Reason codes of the rejections that the episode decides. A reference that is not known is also a
# reason to turn down a stop, and is named with those.
AFTER_ANSWER = "after_answer"
NO_SUCH_TOOL = "no_such_tool"
SOURCE_NOT_FOUND = "source_not_found"

# The key under which the limits of the harness are put on record in the settings of the task.
HARNESS = "harness"

# The kind of a rejected proposal that is a stretch of output, not an element.
OUTPUT = "output"

_KINDS: dict[type, str] = {
    Note: "note",
    NewQuestion: "question",
    Close: "close",
    Retract: "retract",
    Guess: "hypothesis",
    DeadEnd: "dead_end",
    Search: "search",
    Open: "open",
    Answer: "answer",
    Unparsed: OUTPUT,
}


class EpisodeError(RuntimeError):
    """The episode was driven out of turn: a step without a context, or anything after the end."""


@dataclass(frozen=True, slots=True)
class Completion:
    """What a model returned for a context, and what producing it took."""

    text: str
    model: str
    tokens_in: int = 0
    tokens_cached: int = 0
    tokens_out: int = 0
    wall_ms: int = 0
    params: Mapping[str, CanonicalValue] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Harness:
    """What an episode works with besides its stores: tools, a renderer, limits and a detector.

    `max_vetoes` is how often a stop is turned down for what is still pending before an answer is
    let through as it is. `exhaustion` tells for which questions the search has run dry.
    """

    search: SearchTool
    renderer: Renderer
    fetch: FetchTool | None = None
    max_steps: int = 16
    context_tokens: int = 8_000
    max_vetoes: int = 2
    exhaustion: Exhaustion = field(default_factory=RateDetection)


class _Rejected(Exception):
    """A proposal cannot be carried out. What it did so far stays; the rest of it is not attempted."""

    def __init__(self, reason_code: str, detail: Mapping[str, CanonicalValue]) -> None:
        super().__init__(reason_code)
        self.reason_code = reason_code
        self.detail = detail


class Episode:
    """A task in progress. Ask for the `context`, let a model continue it, and `step` with what it wrote."""

    def __init__(self, kernel: Kernel, harness: Harness, clock: Clock) -> None:
        self._kernel = kernel
        self._harness = harness
        self._clock = clock
        self._context: str | None = None
        self._labels: dict[str, str] = {}
        self._exhausted: frozenset[str] = frozenset()
        self._answered = False

    @classmethod
    def open(cls, spec: TaskSpec, ports: Ports, harness: Harness) -> Episode:
        """Open a task, its first question, which is the question of the task itself, and the parts of it.

        The limits of the harness go on record in the settings of the task, under `harness`.
        """
        limits: dict[str, CanonicalValue] = {
            "max_steps": harness.max_steps,
            "context_tokens": harness.context_tokens,
            "max_vetoes": harness.max_vetoes,
        }
        components = {"parser": PARSER, "renderer": harness.renderer.name, "exhaustion": harness.exhaustion.name}
        kernel = Kernel.open(replace(spec, settings={**spec.settings, HARNESS: limits}), ports, components)
        root = question_id(spec.task, spec.question_text)

        kernel.record(OpType.QUESTION_OPENED, KERNEL, {"question_id": root, "text": spec.question_text})

        for part in spec.parts:
            kernel.record(
                OpType.QUESTION_OPENED,
                KERNEL,
                {"question_id": question_id(spec.task, part), "text": part, "parent": root},
            )

        return cls(kernel, harness, ports.clock)

    @property
    def kernel(self) -> Kernel:
        """The kernel that writes this episode's log."""
        return self._kernel

    @property
    def done(self) -> bool:
        """Whether the episode has ended, with an answer or without one."""
        return self._kernel.state.sealed

    def context(self) -> str:
        """Return the context for the next step. Asking again before the step returns the same text.

        Raises:
            EpisodeError: if the episode has ended.
        """
        if self.done:
            raise EpisodeError("the episode has ended")

        if self._context is None:
            self._context = self._render()

        return self._context

    def step(self, completion: Completion) -> None:
        """Take what a model wrote for the current context and carry out what it proposes.

        Raises:
            EpisodeError: if no context was asked for since the last step, or the episode has ended.
        """
        if self.done or self._context is None:
            raise EpisodeError("a step answers a context: ask for the context first")

        # What is parsed is what is stored, so that replaying the stored output proposes the same.
        output = completion.text.encode("utf-8", errors="replace")

        self._record_call(completion, self._context, output)
        self._context = None
        self._labels = {}
        actor = f"policy:{completion.model}"

        for proposal in parse(output.decode("utf-8")):
            kind = _KINDS[type(proposal)]

            if self._answered:
                self._kernel.reject(kind, AFTER_ANSWER, {})
                continue

            try:
                self._apply(proposal, actor)
            except _Rejected as rejected:
                self._kernel.reject(kind, rejected.reason_code, rejected.detail)

        if self._answered or self._kernel.step >= self._harness.max_steps:
            self._kernel.seal()

    def fork(self) -> Episode:
        """Return an episode that continues from this point on its own, with the same tools."""
        fork = Episode(self._kernel.fork(), self._harness, self._clock)
        fork._context = self._context
        fork._exhausted = self._exhausted

        return fork

    def _may_hold_back(self) -> bool:
        """Tell whether a stop may still be turned down for what is pending: not too often, and not at the last step."""
        return (
            self._kernel.state.stops_vetoed < self._harness.max_vetoes and self._kernel.step < self._harness.max_steps
        )

    def _render(self) -> str:
        kernel, renderer, budget = self._kernel, self._harness.renderer, self._harness.context_tokens

        kernel.next_step()

        view = TaskView(kernel.state, kernel.entries(), kernel.blobs)
        self._exhausted = self._harness.exhaustion.exhausted(view, kernel.step, self._harness.max_steps)
        rendered = renderer.render(replace(view, exhausted=self._exhausted), budget)
        body: dict[str, CanonicalValue] = {
            "renderer": renderer.name,
            "view_hash": kernel.blobs.put(rendered.text.encode("utf-8")),
            "tokens_est": rendered.tokens,
            "budget": budget,
        }

        if rendered.memo is not None:
            body["memo"] = rendered.memo

        kernel.record(OpType.VIEW_RENDERED, KERNEL, body)

        return rendered.text

    def _record_call(self, completion: Completion, context: str, output: bytes) -> None:
        body: dict[str, CanonicalValue] = {
            "role": POLICY,
            "model": completion.model,
            "params_hash": digest_of(completion.params),
            "input_blob": blob_id(context.encode("utf-8")),
            "output_blob": self._kernel.blobs.put(output),
            "tokens_in": completion.tokens_in,
            "tokens_cached": completion.tokens_cached,
            "tokens_out": completion.tokens_out,
            "wall_ms": completion.wall_ms,
        }

        self._kernel.record(OpType.MODEL_CALLED, KERNEL, body)

    def _claim(self, reference: str) -> str:
        known = self._labels.get(reference) or Symbols.of(self._kernel.state).claims.get(reference)

        if known is None:
            raise _Rejected(UNKNOWN_REFERENCE, {"reference": reference})

        return known

    def _question(self, reference: str) -> str:
        known = Symbols.of(self._kernel.state).questions.get(reference)

        if known is None:
            raise _Rejected(UNKNOWN_REFERENCE, {"reference": reference})

        return known

    def _propose(self, op_type: OpType, actor: str, body: Mapping[str, CanonicalValue]) -> None:
        """Record what the model proposes, or give up on the proposal if an invariant forbids it."""
        try:
            self._kernel.record(op_type, actor, body)
        except LogInvariantError as error:
            raise _Rejected(error.code.value, {"body": body}) from error

    @singledispatchmethod
    def _apply(self, proposal: Proposal, actor: str) -> None:
        raise TypeError(f"no way to apply {proposal!r}")

    @_apply.register
    def _(self, proposal: Unparsed, actor: str) -> None:
        self._kernel.reject(OUTPUT, proposal.reason, {"fragment": proposal.fragment})

    @_apply.register
    def _(self, proposal: Note, actor: str) -> None:
        claim = self._claim(proposal.claim) if proposal.claim is not None else self._note(proposal, actor)

        if proposal.label is not None:
            self._labels[proposal.label] = claim

        for quote in proposal.quotes:
            self._kernel.anchor(claim, quote.text, quote.polarity)

    def _note(self, proposal: Note, actor: str) -> str:
        task = self._kernel.state.task
        claim = text_claim_id(task, proposal.text)
        body: dict[str, CanonicalValue] = {"claim_id": claim, "text": proposal.text}

        if proposal.question is not None:
            body["for_question"] = self._question(proposal.question)

        self._propose(OpType.CLAIM_NOTED, actor, body)

        return claim

    @_apply.register
    def _(self, proposal: NewQuestion, actor: str) -> None:
        task = self._kernel.state.task
        body: dict[str, CanonicalValue] = {"question_id": question_id(task, proposal.text), "text": proposal.text}

        if proposal.parent is not None:
            body["parent"] = self._question(proposal.parent)

        self._propose(OpType.QUESTION_OPENED, actor, body)

    @_apply.register
    def _(self, proposal: Close, actor: str) -> None:
        body: dict[str, CanonicalValue] = {"question_id": self._question(proposal.question)}

        if proposal.claims:
            body["outcome"] = Outcome.ANSWERED.value
            body["by_claims"] = sorted({self._claim(reference) for reference in proposal.claims})
        else:
            body["outcome"] = Outcome.ABANDONED.value

        self._propose(OpType.QUESTION_CLOSED, actor, body)

    @_apply.register
    def _(self, proposal: Retract, actor: str) -> None:
        body: dict[str, CanonicalValue] = {"claim_id": self._claim(proposal.claim), "reason_text": proposal.reason}

        self._propose(OpType.CLAIM_RETRACTED, actor, body)

    @_apply.register
    def _(self, proposal: Guess, actor: str) -> None:
        body: dict[str, CanonicalValue] = {
            "hyp_id": hypothesis_id(self._kernel.state.task, proposal.text),
            "text": proposal.text,
            "origin": Origin.PARAMETRIC.value,
        }

        self._propose(OpType.HYPOTHESIS_NOTED, actor, body)

    @_apply.register
    def _(self, proposal: DeadEnd, actor: str) -> None:
        body: dict[str, CanonicalValue] = {"target": self._question(proposal.question), "reason_text": proposal.reason}

        self._propose(OpType.DEAD_END_NOTED, actor, body)

    @_apply.register
    def _(self, proposal: Search, actor: str) -> None:
        tool = self._harness.search
        query = query_id(tool.name, proposal.query)
        body: dict[str, CanonicalValue] = {"query_id": query, "text": proposal.query, "tool": tool.name}

        if proposal.question is not None:
            body["for_question"] = self._question(proposal.question)

        self._propose(OpType.QUERY_ISSUED, actor, body)

        started = self._clock.now_ms()
        documents = tool.search(proposal.query)
        wall_ms = self._clock.now_ms() - started
        results: list[CanonicalValue] = []

        for document in documents:
            self._kernel.record_source(document)
            results.append({"url": document.url, "raw_blob": blob_id(document.content)})

        self._kernel.record(OpType.QUERY_RETURNED, KERNEL, {"query_id": query, "results": results, "wall_ms": wall_ms})

    @_apply.register
    def _(self, proposal: Open, actor: str) -> None:
        tool = self._harness.fetch

        if tool is None:
            raise _Rejected(NO_SUCH_TOOL, {"url": proposal.url})

        try:
            document = tool.fetch(proposal.url)
        except SourceNotFound as error:
            raise _Rejected(SOURCE_NOT_FOUND, {"url": proposal.url}) from error

        self._kernel.record_source(document)

    @_apply.register
    def _(self, proposal: Answer, actor: str) -> None:
        self._kernel.record(OpType.STOP_REQUESTED, actor, {})

        try:
            cited = sorted({self._claim(reference) for reference in proposal.cites})
        except _Rejected:
            self._kernel.record(OpType.STOP_VETOED, KERNEL, {"reasons": [UNKNOWN_REFERENCE]})
            return

        reasons = [] if citable_claims(self._kernel.state).issuperset(cited) else [CITED_NOT_CITABLE]

        if self._may_hold_back():
            # What the model was shown as exhausted, when it chose to stop, holds its answer back no longer.
            reasons += objections(self._kernel.state, cited, self._exhausted)

        if reasons:
            self._kernel.record(OpType.STOP_VETOED, KERNEL, {"reasons": sorted(reasons)})
            return

        answer_blob = self._kernel.blobs.put(proposal.text.encode("utf-8"))

        self._kernel.record(OpType.ANSWER_COMMITTED, KERNEL, {"answer_blob": answer_blob, "cited": cited})
        self._answered = True
