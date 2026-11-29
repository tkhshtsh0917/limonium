"""Anchoring a quote: finding where in the stored text a quote occurs.

A model states a quote, never a position. The quote is searched in the texts of the task, first byte
for byte and then after normalizing both sides, and the place found is returned as a byte span. A
quote that occurs nowhere is rejected: there is no approximate matching.

The search is part of the contract. Two implementations must find the same candidates in the same
order, so the rules below are exact:

- An exact candidate is every byte offset at which the quote, without white space at its ends, occurs.
- A normalized candidate is found on a folded view of the text. The text is cut into units, each a
  character with the characters that combine with it; every unit is folded on its own; runs of white
  space become one space. A candidate is an occurrence of the normalized quote that starts at the
  beginning of a unit and ends at the end of one, so the text it covers normalizes to the normalized
  quote. Folding unit by unit can differ from folding a stretch as a whole when a character without
  a combining class decomposes into combining marks; such a stretch is not found.
- Candidates are ordered by the given order of the texts and then by position. Exact candidates, if
  there are any, are the only candidates.
"""

from .quote import DEFAULT_QUOTE_LIMITS, Anchor, QuoteLimits, QuoteRejected, QuoteRejection
from .search import anchor_quote

__all__ = ["Anchor", "DEFAULT_QUOTE_LIMITS", "QuoteLimits", "QuoteRejected", "QuoteRejection", "anchor_quote"]
