"""Write the roots in ``written_by_0_2_2/`` as limonium 0.2.2 wrote them: the fixed files the tests read.

Run it with the source and the tests of the tag ``v0.2.2`` ahead of everything else on the path, so
that 0.2.2 writes the files, and with the directory to write to as its argument::

    git archive v0.2.2 | tar -x -C /tmp/v0.2.2
    PYTHONPATH=/tmp/v0.2.2/src:/tmp/v0.2.2/tests:/tmp/v0.2.2/tests/local \
        python tests/fixtures/write_0_2_2.py tests/fixtures/written_by_0_2_2

It writes two roots, each with the task ``acme`` of case 1: ``ran``, carried for two steps by a
running task that synced after each, and ``stopped``, which then recorded a step more and stopped
its sync after the open log was renamed.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from running_setup import carried
from task_setup import run, went_on

import limonium
from limonium.local import RunningTask, load_task


def main() -> None:
    target = Path(sys.argv[1])

    if limonium.__version__ != "0.2.2":
        raise SystemExit(f"limonium {limonium.__version__} is on the path, not 0.2.2")

    if target.exists():
        raise SystemExit(f"{target} exists: remove it first")

    run(target / "ran", 2)
    run(target / "stopped", 1)

    with RunningTask(target / "stopped", "acme") as task:
        carried(went_on(task), 1, steps=1)
        last = task.entries()[-1].seq

    directory = target / "stopped" / "tasks" / "acme"
    first = load_task(target / "stopped", "acme").manifest.entries + 1
    # The key 0.2.2 gave a segment: the entries it holds, and no digest.
    os.replace(directory / "open.jsonl", directory / f"log/{first:020}-{last:020}.jsonl")

    for lock in target.glob("*/tasks/acme/writer.lock"):
        lock.unlink()


if __name__ == "__main__":
    main()
