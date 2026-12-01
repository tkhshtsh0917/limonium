"""Going on with a task whose process stopped: the step it stopped in ends there, as if it had ended normally."""

from __future__ import annotations

from ..contract import OpType
from ..kernel import KERNEL, Kernel, Ports
from ..kernel.sources import unfinished_source
from .harness import EpisodeError, Harness


def resume_task(ports: Ports, harness: Harness) -> Kernel:
    """Return a kernel for the task whose log ``ports`` holds, which goes on from where the log stops.

    Unless the task was sealed, record that it goes on, finish recording a source whose fetch it
    stopped in, and end the step it stopped in at whatever point it stopped: seal the task if it holds an answer or has reached its last step, as the end of
    the step would have. The rest of what the policy proposed in that step is not carried out, and no
    notes are written for it.

    A task that had not begun its first step is not resumed: what its opening recorded cannot tell
    whether the opening was whole. Open it again.

    Raises:
        EpisodeError: if the task had not begun its first step.
        LogInvariantError: if the log is empty or breaks an invariant.
        BlobNotFound: if the task's configuration is not in the blob store.
    """
    kernel = Kernel.resume(ports)
    state = kernel.state

    if state.sealed:
        return kernel

    if state.step == 0:
        raise EpisodeError("the task had not begun its first step: open it again")

    unfinished = unfinished_source(kernel.entries())
    kernel.record(OpType.RUN_RESUMED, KERNEL, {})

    if unfinished is not None:
        kernel.finish_source(*unfinished)

    if state.answer is not None or kernel.step >= harness.max_steps:
        kernel.seal()

    return kernel
