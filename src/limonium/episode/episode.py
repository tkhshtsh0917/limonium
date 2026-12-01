"""The episode itself: a context is asked for, a model continues it, and a step carries out what it wrote."""

from __future__ import annotations

from ..kernel import Kernel, Ports, TaskSpec
from ..parse import parse
from ..ports import Advice, Clock, Completion
from .applying import apply
from .exchange import record_call, record_notes, record_outside, render_context
from .harness import EpisodeError, Harness
from .opening import open_task
from .resuming import resume_task
from .turn import Turn


class Episode:
    """A task in progress. Ask for the `context`, let a model continue it, and `step` with what it wrote."""

    def __init__(self, kernel: Kernel, harness: Harness, clock: Clock) -> None:
        self._kernel = kernel
        self._harness = harness
        self._clock = clock
        self._context: str | None = None
        self._exhausted: frozenset[str] = frozenset()

    @classmethod
    def open(cls, spec: TaskSpec, ports: Ports, harness: Harness) -> Episode:
        """Open a task, its first question, which is the question of the task itself, and the parts of it.

        The limits of the harness go on record in the settings of the task, under `harness`.
        """
        return cls(open_task(spec, ports, harness), harness, ports.clock)

    @classmethod
    def resume(cls, ports: Ports, harness: Harness) -> Episode:
        """Go on with the task whose log ``ports`` holds, after the process that wrote it stopped.

        The step it stopped in is over: the next context begins the next step. See `resume_task`.
        """
        return cls(resume_task(ports, harness), harness, ports.clock)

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
            self._context, self._exhausted = render_context(self._kernel, self._harness)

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

        record_call(self._kernel, completion, self._context, output)
        self._context = None
        turn = Turn(self._kernel, self._harness, self._clock, f"policy:{completion.model}", self._exhausted)

        for proposal in parse(output.decode("utf-8")):
            apply(proposal, turn)

        if turn.answered or self._kernel.step >= self._harness.max_steps:
            self._kernel.seal()
        elif self._harness.state_writer is not None:
            writer = self._harness.state_writer
            record_notes(self._kernel, writer.name, writer.write(turn.view()))

    def record_helper(self, purpose: str, said: Advice, name: str) -> None:
        """Record a call that whoever drives the episode made beside the policy: of the helper ``name``, for ``purpose``.

        A purpose is written as in ``score.queries``. The call is billed and replayed, and changes nothing else.

        Raises:
            EpisodeError: if the episode has ended.
            ValueError: if ``purpose`` is one the harness records its own calls for.
            OpValidationError: if ``purpose`` is not written as a purpose is.
        """
        if self.done:
            raise EpisodeError("the episode has ended")

        record_outside(self._kernel, purpose, name, said)

    def fork(self) -> Episode:
        """Return an episode that continues from this point on its own, with the same tools."""
        fork = Episode(self._kernel.fork(), self._harness, self._clock)
        fork._context = self._context
        fork._exhausted = self._exhausted

        return fork
