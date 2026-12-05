"""An episode: one task carried forward step by step.

The episode stands between a model and the kernel. It renders the context, takes the model's output
as text, reads the proposals in it, and passes each to the kernel, calling tools where a proposal asks
for one. It never calls a model: whoever drives the episode does, so that a training loop keeps
control of generation.

Rewards are not returned from a step. They are computed from the log afterwards.
"""

from ..ports import Completion
from .driving import Policy, carry_out
from .episode import Episode
from .harness import Advisers, EpisodeError, Harness, QuoteRepeats, Repeats
from .names import (
    ADVISERS,
    AFTER_ANSWER,
    ALREADY_SEARCHED,
    HARNESS,
    NO_SUCH_TOOL,
    OUTPUT,
    QUOTE_REPEATS,
    REPEATS,
    SOURCE_NOT_FOUND,
    STATE_WRITER,
)

__all__ = [
    "ADVISERS",
    "AFTER_ANSWER",
    "ALREADY_SEARCHED",
    "HARNESS",
    "NO_SUCH_TOOL",
    "OUTPUT",
    "QUOTE_REPEATS",
    "REPEATS",
    "SOURCE_NOT_FOUND",
    "STATE_WRITER",
    "Advisers",
    "Completion",
    "Episode",
    "EpisodeError",
    "Harness",
    "Policy",
    "QuoteRepeats",
    "Repeats",
    "carry_out",
]
