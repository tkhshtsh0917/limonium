"""What an episode is given besides its stores, what a model hands back, and the error of driving it out of turn."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from ..contract import CanonicalValue
from ..gates import RateDetection
from ..ports import Exhaustion, FetchTool, Renderer, SearchTool


class EpisodeError(RuntimeError):
    """The episode was driven out of turn: a step without a context, or anything after the end."""


@dataclass(frozen=True, slots=True)
class Completion:
    """What a model returned for a context, and what producing it took.

    `text` is everything the model wrote, with any thinking it wrote out. Where a chat template
    opens the model's turn itself, as with ``<think>``, the caller puts that opening back in front
    of what the model continued it with: without it, the thinking cannot be told from the rest.
    `tokens_in` counts the whole input, and `tokens_cached` the part of it that was read from a cache.
    """

    text: str
    model: str
    tokens_in: int = 0
    tokens_cached: int = 0
    tokens_out: int = 0
    wall_ms: int = 0
    params: Mapping[str, CanonicalValue] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Harness:
    """What an episode works with besides its stores: tools, a renderer, limits and a detector.

    `max_vetoes` is how often a stop is turned down for what is still pending before an answer is
    let through as it is. `exhaustion` tells for which questions the search has run dry.
    """

    search: SearchTool
    renderer: Renderer
    fetch: FetchTool | None = None
    max_steps: int = 16
    context_tokens: int = 8_000
    max_vetoes: int = 2
    exhaustion: Exhaustion = field(default_factory=RateDetection)
