"""Trajectories: the contexts of a log are checked by rendering them again."""

from __future__ import annotations

import pytest
from trajectory_setup import FOUNDER, SEARCH, run

from limonium import Rendered, TaskView
from limonium.gates import NoDetection, WindowDetection
from limonium.render import Ledger, Rewrite
from limonium.trajectory import TrajectoryError, check_views

EMPTY_SEARCHES = "".join(f'<search question="q2">nothing {number}</search>' for number in range(3))


def test_the_contexts_of_a_log_come_out_the_same_when_rendered_again() -> None:
    episode, ports, _ = run(f"{SEARCH}{EMPTY_SEARCHES}", FOUNDER, "Thinking.")

    episode.context()

    check_views(episode.kernel.entries(), ports.blobs, Ledger(), WindowDetection())


def test_a_log_is_checked_with_what_its_task_was_opened_with() -> None:
    episode, ports, _ = run(SEARCH)
    entries = episode.kernel.entries()

    with pytest.raises(TrajectoryError, match="opened with the renderer ledger@2\\+greedy\\+break_even"):
        check_views(entries, ports.blobs, Ledger(rewrite=Rewrite.NEVER), WindowDetection())

    with pytest.raises(TrajectoryError, match="opened with the exhaustion window@0\\+w3, not none@0"):
        check_views(entries, ports.blobs, Ledger(), NoDetection())


def test_a_context_that_comes_out_differently_is_named() -> None:
    class Drifting(Ledger):
        """A renderer that keeps its name and changes what it shows from the second step on."""

        def render(self, view: TaskView, budget: int) -> Rendered:
            rendered = super().render(view, budget)

            return rendered if view.state.step == 0 else Rendered(rendered.text + "!", rendered.tokens, rendered.memo)

    episode, ports, _ = run(SEARCH, FOUNDER)

    with pytest.raises(TrajectoryError, match="the context of step 2 comes out differently"):
        check_views(episode.kernel.entries(), ports.blobs, Drifting(), WindowDetection())


def test_the_detector_sees_the_limits_the_task_was_opened_with() -> None:
    class Recording(WindowDetection):
        def __init__(self) -> None:
            super().__init__()
            self.asked: list[tuple[int, int]] = []

        def exhausted(self, view: TaskView, step: int, max_steps: int) -> frozenset[str]:
            self.asked.append((step, max_steps))

            return super().exhausted(view, step, max_steps)

    episode, ports, _ = run(SEARCH)
    detector = Recording()

    check_views(episode.kernel.entries(), ports.blobs, Ledger(), detector)

    assert detector.asked == [(1, 16)]
