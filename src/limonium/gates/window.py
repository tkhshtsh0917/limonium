"""The plain detectors: one that finds nothing, and one that looks for searches in a row that returned nothing new."""

from __future__ import annotations

from collections import defaultdict

from ..ports import TaskView
from .progress import pending_questions


class NoDetection:
    """Finds no search exhausted: what the detectors are compared with."""

    name = "none@0"

    def exhausted(self, view: TaskView, step: int, max_steps: int) -> frozenset[str]:
        """Return no question."""
        return frozenset()


class WindowDetection:
    """Finds a question exhausted when none of its last searches returned a document new to the task."""

    def __init__(self, window: int = 3) -> None:
        self._window = window
        self.name = f"window@0+w{window}"

    def exhausted(self, view: TaskView, step: int, max_steps: int) -> frozenset[str]:
        """Return the pending questions whose last searches all came back with nothing new."""
        returned: dict[str, list[tuple[int, int]]] = defaultdict(list)

        for query in view.state.queries.values():
            for issue in query.issues:
                if issue.for_question is not None and issue.returned is not None:
                    returned[issue.for_question].append((issue.seq, issue.returned.n_new))

        return frozenset(
            question
            for question in pending_questions(view.state)
            if len(returned[question]) >= self._window
            and not any(n_new for _, n_new in sorted(returned[question])[-self._window :])
        )
