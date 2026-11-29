"""Replay: carrying a recorded task out again, without a model and without the tools.

What the model wrote and what the tools returned are in the log and the blobs. Replaying them through
a fresh episode must arrive at the same state and render the same contexts: that is what makes a
log a record of the task, and not only of its outcome.
"""

from .replaying import replay
from .tools import ReplayError

__all__ = ["ReplayError", "replay"]
