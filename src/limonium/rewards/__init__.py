"""Rewards: what each step of a task earned, computed from its log.

A reward is never stored. Each step earns the sum, over a handful of terms, of a weight times a
quantity read off the log. What a step earned depends on the log up to the end of that step only, so
the rewards of a prefix of a log are the first rewards of the whole log.
"""

from .computing import rewards
from .terms import DEFAULT_WEIGHTS, NO_LABELS, Labels, StepReward, Weights, exact_match

__all__ = ["DEFAULT_WEIGHTS", "Labels", "NO_LABELS", "StepReward", "Weights", "exact_match", "rewards"]
