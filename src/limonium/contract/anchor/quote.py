"""What a quote must satisfy, what anchoring it gives, and why a quote is rejected."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from ..ids import Span
from ..vocabulary import Match


class QuoteRejection(StrEnum):
    """Why a quote was not anchored."""

    TOO_SHORT = "quote_too_short"
    TOO_LONG = "quote_too_long"
    NOT_FOUND = "quote_not_found"
    # Not found, when the same quote for the same claim was not found before. Only a harness that asks for it says so.
    NOT_FOUND_AGAIN = "quote_not_found_again"


class QuoteRejected(ValueError):
    """A quote could not be anchored. `reason` says why."""

    def __init__(self, reason: QuoteRejection, message: str) -> None:
        super().__init__(f"{reason.value}: {message}")
        self.reason = reason


@dataclass(frozen=True, slots=True)
class QuoteLimits:
    """The length a quote may have, in characters of its normalized form.

    A quote that is too short occurs in many places and says nothing about its source.
    """

    min_characters: int = 12
    max_characters: int = 400


DEFAULT_QUOTE_LIMITS = QuoteLimits()


@dataclass(frozen=True, slots=True)
class Anchor:
    """Where a quote was found: the first candidate, how it matched, and how many candidates there were."""

    span: Span
    match: Match
    n_candidates: int
