"""What an episode is given besides its stores, who advises it, and the error of driving it out of turn."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from ..gates import RateDetection
from ..ports import Exhaustion, FetchTool, Renderer, SearchAdviser, SearchTool, StateWriter, StopAdviser


class EpisodeError(RuntimeError):
    """The episode was driven out of turn: a step without a context, or anything after the end."""


class Repeats(StrEnum):
    """What becomes of a search the task has issued before: it is carried out again, or turned down."""

    CARRIED_OUT = "carried_out"
    TURNED_DOWN = "turned_down"


class QuoteRepeats(StrEnum):
    """What a quote that is not found is rejected for, when the same quote for the same claim was not found before.

    It is always looked for again: a document that came in since may hold it. `TOLD_AGAIN` rejects it
    as ``quote_not_found_again`` rather than ``quote_not_found``, so that the model is told it repeats itself.
    """

    SAME_REASON = "same_reason"
    TOLD_AGAIN = "told_again"


@dataclass(frozen=True, slots=True)
class Advisers:
    """Who is asked for advice during an episode, if anyone. What they say is recorded and changes nothing."""

    stop: StopAdviser | None = None
    search: SearchAdviser | None = None


@dataclass(frozen=True, slots=True)
class Harness:
    """What an episode works with besides its stores: tools, a renderer, limits and a detector.

    `max_vetoes` is how often a stop is turned down for what is still pending before an answer is
    let through as it is. `exhaustion` tells for which questions the search has run dry. `advisers`
    are asked about stops and searches; what they say is recorded and changes nothing. `state_writer`
    writes notes on the task after every step that does not end it; a renderer may show them.
    `repeats` says whether a search the task has issued before is carried out again. Over a corpus
    that does not change it brings the same documents, and turning it down tells the model so.
    `quote_repeats` says whether a quote not found again for the same claim is told so.
    """

    search: SearchTool
    renderer: Renderer
    fetch: FetchTool | None = None
    max_steps: int = 16
    context_tokens: int = 8_000
    max_vetoes: int = 2
    exhaustion: Exhaustion = field(default_factory=RateDetection)
    advisers: Advisers = field(default_factory=Advisers)
    state_writer: StateWriter | None = None
    repeats: Repeats = Repeats.CARRIED_OUT
    quote_repeats: QuoteRepeats = QuoteRepeats.SAME_REASON
