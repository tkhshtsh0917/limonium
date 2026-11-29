"""Measure what a step of a task costs the harness: rendering the context, and carrying out what the model wrote.

Usage: python scripts/measure_step.py

The task is the one `measure_fork` builds: every step makes one search, which returns one new
document, and notes one claim with a quote from the document of the step before. No model is
called. Times are medians over the last eight steps of a task of the given length.
"""

from __future__ import annotations

import platform
import statistics
import time

from measure_fork import Blank, Pages

from limonium import (
    Completion,
    Episode,
    Exhaustion,
    Harness,
    ManualClock,
    MemoryBlobStore,
    MemoryLog,
    Ports,
    Renderer,
    TaskSpec,
)
from limonium.contract import Criteria
from limonium.gates import NoDetection, RateDetection
from limonium.render import AppendOnly, Ledger

LENGTHS = (16, 64, 256)
LAST = 8


def timed(renderer: Renderer, exhaustion: Exhaustion, steps: int) -> tuple[float, float]:
    """Return the median times, in milliseconds, of rendering a context and of taking a step."""
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock())
    harness = Harness(search=Pages(), renderer=renderer, max_steps=steps + 1, exhaustion=exhaustion)
    episode = Episode.open(TaskSpec("task-1", "What holds?", Criteria(0, 1)), ports, harness)
    rendering, stepping = [], []

    for step in range(1, steps + 1):
        note = f"<note>Fact {step - 1} holds.<support>fact number {step - 1} holds</support></note>" if step > 1 else ""
        started = time.perf_counter_ns()
        episode.context()
        rendered = time.perf_counter_ns()
        episode.step(Completion(text=f"{note}<search>{step}</search>", model="script@1"))
        rendering.append((rendered - started) / 1_000_000)
        stepping.append((time.perf_counter_ns() - rendered) / 1_000_000)

    return statistics.median(rendering[-LAST:]), statistics.median(stepping[-LAST:])


def main() -> None:
    setups: list[tuple[str, Renderer, Exhaustion]] = [
        ("no rendering, no detection", Blank(), NoDetection()),
        ("append_only, rate detection", AppendOnly(), RateDetection()),
        ("ledger, rate detection", Ledger(), RateDetection()),
    ]

    print(
        f"Python {platform.python_version()} on {platform.system()} {platform.machine()}; medians of the last {LAST} steps"
    )
    print(f"{'setup':<28} {'steps':>6} {'render (ms)':>12} {'step (ms)':>10}")

    for name, renderer, exhaustion in setups:
        for steps in LENGTHS:
            render_ms, step_ms = timed(renderer, exhaustion, steps)

            print(f"{name:<28} {steps:>6} {render_ms:>12.2f} {step_ms:>10.2f}")


if __name__ == "__main__":
    main()
