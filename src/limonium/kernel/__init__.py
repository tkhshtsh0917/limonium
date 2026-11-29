"""The kernel: the single writer of a task's log.

Everything that changes a task goes through the kernel. It gives each op its position and its time,
checks it against the invariants of the log, appends it and advances the state. Models and tools never
write: what they state reaches the log only as an op the kernel has committed, and what a model
proposes in breach of an invariant is recorded as rejected, not raised.
"""

from .config import quote_limits_of
from .kernel import Kernel
from .names import INVALID_OP, KERNEL, QUOTE
from .spec import Ports, TaskSpec

__all__ = ["INVALID_OP", "KERNEL", "QUOTE", "Kernel", "Ports", "TaskSpec", "quote_limits_of"]
