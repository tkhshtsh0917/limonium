"""Measure what a fork of a task costs: the time it takes and the memory it holds, by the length of the task.

Usage: python scripts/measure_fork.py

A task is built in memory in which every step makes one search, which returns one new document, and
notes one claim with a quote from the document of the step before. The task is then forked many
times at its end.
"""

from __future__ import annotations

import platform
import statistics
import time
import tracemalloc
from collections.abc import Sequence

from limonium import (
    Completion,
    Episode,
    Fetched,
    Harness,
    ManualClock,
    MemoryBlobStore,
    MemoryLog,
    Ports,
    Rendered,
    TaskSpec,
    TaskView,
)
from limonium.contract import Criteria
from limonium.gates import NoDetection

LENGTHS = (16, 64, 256, 1024)
FORKS = 200


class Pages:
    """A search tool that returns one document of its own for every query."""

    name = "pages@1"

    def search(self, query: str) -> Sequence[Fetched]:
        text = f"Page {query} says that fact number {query} holds. " + "It goes on at some length. " * 16

        return [Fetched(self.name, f"https://example.org/{query}", f"site-{query}.example", text.encode())]


class Blank:
    """A renderer that shows nothing: building the task should cost as little as possible."""

    name = "blank@measure"

    def render(self, view: TaskView, budget: int) -> Rendered:
        return Rendered("", 0)


def built(steps: int) -> Episode:
    """Return a task that has taken ``steps`` steps."""
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock())
    harness = Harness(search=Pages(), renderer=Blank(), max_steps=steps + 1, exhaustion=NoDetection())
    episode = Episode.open(TaskSpec("task-1", "What holds?", Criteria(0, 1)), ports, harness)

    for step in range(1, steps + 1):
        note = f"<note>Fact {step - 1} holds.<support>fact number {step - 1} holds</support></note>" if step > 1 else ""

        episode.context()
        episode.step(Completion(text=f"{note}<search>{step}</search>", model="script@1"))

    return episode


def measured(episode: Episode) -> tuple[float, float]:
    """Return the median time of a fork in microseconds, and the memory a fork holds in kibibytes."""
    times = []

    for _ in range(FORKS):
        started = time.perf_counter_ns()
        episode.fork()
        times.append((time.perf_counter_ns() - started) / 1_000)

    tracemalloc.start()
    before, _ = tracemalloc.get_traced_memory()
    forks = [episode.fork() for _ in range(FORKS)]
    after, _ = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    return statistics.median(times), (after - before) / len(forks) / 1024


def main() -> None:
    print(f"Python {platform.python_version()} on {platform.system()} {platform.machine()}; {FORKS} forks per length")
    print(f"{'steps':>6} {'entries':>8} {'claims':>7} {'time per fork (us)':>19} {'memory per fork (KiB)':>22}")

    for steps in LENGTHS:
        episode = built(steps)
        microseconds, kibibytes = measured(episode)
        state = episode.kernel.state

        print(f"{steps:>6} {state.seq:>8} {len(state.claims):>7} {microseconds:>19.1f} {kibibytes:>22.1f}")


if __name__ == "__main__":
    main()
