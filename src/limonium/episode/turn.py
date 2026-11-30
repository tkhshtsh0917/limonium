"""One step while it is carried out: what its proposals may refer to, and how they reach the kernel."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from ..contract import CanonicalValue, LogInvariantError, OpType
from ..gates import UNKNOWN_REFERENCE
from ..kernel import Kernel
from ..ports import Clock, TaskView
from ..symbols import Symbols
from .harness import Harness


class Rejected(Exception):
    """A proposal cannot be carried out. What it did so far stays; the rest of it is not attempted."""

    def __init__(self, reason_code: str, detail: Mapping[str, CanonicalValue]) -> None:
        super().__init__(reason_code)
        self.reason_code = reason_code
        self.detail = detail


@dataclass(slots=True)
class Turn:
    """A step in progress: what it works with, and what its proposals have established so far.

    `actor` is the model whose output is carried out. `exhausted` holds the questions the context of
    the step showed as running dry. `labels` are the names the model gave, in this step, to claims
    it noted. `answered` is set once an answer is committed.
    """

    kernel: Kernel
    harness: Harness
    clock: Clock
    actor: str
    exhausted: frozenset[str]
    labels: dict[str, str] = field(default_factory=dict)
    answered: bool = False

    def claim(self, reference: str) -> str:
        """Return the claim that ``reference`` names: by a label of this step, or by its symbol.

        Raises:
            Rejected: if no claim is known by that name.
        """
        known = self.labels.get(reference) or Symbols.of(self.kernel.state).claims.get(reference)

        if known is None:
            raise Rejected(UNKNOWN_REFERENCE, {"reference": reference})

        return known

    def question(self, reference: str) -> str:
        """Return the question that ``reference`` names by its symbol.

        Raises:
            Rejected: if no question is known by that name.
        """
        known = Symbols.of(self.kernel.state).questions.get(reference)

        if known is None:
            raise Rejected(UNKNOWN_REFERENCE, {"reference": reference})

        return known

    def propose(self, op_type: OpType, body: Mapping[str, CanonicalValue]) -> None:
        """Record what the model proposes.

        Raises:
            Rejected: if an invariant of the log forbids it.
        """
        try:
            self.kernel.record(op_type, self.actor, body)
        except LogInvariantError as error:
            raise Rejected(error.code.value, {"body": body}) from error

    def view(self) -> TaskView:
        """Return the task as it stands, with the questions the context of the step showed as running dry."""
        kernel = self.kernel

        return TaskView(kernel.state, kernel.entries(), kernel.blobs, self.exhausted)

    def may_hold_back(self) -> bool:
        """Tell whether a stop may still be turned down for what is pending: not too often, and not at the last step."""
        return self.kernel.state.stops_vetoed < self.harness.max_vetoes and self.kernel.step < self.harness.max_steps
