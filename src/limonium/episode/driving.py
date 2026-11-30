"""Carrying an episode to its end with a policy: a function from a context to what a model wrote."""

from __future__ import annotations

from collections.abc import Callable

from ..ports import Completion
from .episode import Episode

Policy = Callable[[str], Completion]


def carry_out(episode: Episode, policy: Policy) -> None:
    """Give ``policy`` the context of each step and step with what it returns, until the episode ends."""
    while not episode.done:
        episode.step(policy(episode.context()))
