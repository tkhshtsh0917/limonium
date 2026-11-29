"""Text normalization for identity and for matching quotes against stored text."""

from __future__ import annotations

import re
import unicodedata

# NFKC and case folding are defined by the Unicode data of the runtime. Assigned characters keep their
# normalization across versions; a code point that is assigned later may normalize differently.
UNICODE_VERSION = unicodedata.unidata_version

# The characters with the Unicode White_Space property, written out so that the rule does not depend
# on what one language's standard library calls whitespace.
_WHITE_SPACE = re.compile(
    "[\u0009-\u000d \u0085   -     　]+",
)

_MAX_FOLDING_ROUNDS = 8


def norm_v1(text: str) -> str:
    """Normalize ``text`` for comparison: fold compatibility forms and case, then collapse whitespace.

    The text is case-folded and put into NFKC repeatedly until it no longer changes, so that the
    result is stable under a second application. Runs of white space then become one space, and white
    space at both ends is removed. Nothing else is changed: no stemming, no handling of spelling
    variants. Use the original text for display.

    Raises:
        ValueError: if folding does not reach a fixed point, which would mean the Unicode data of the
            runtime breaks the stability the rule relies on.
    """
    folded = _fold_to_fixed_point(text)

    return _WHITE_SPACE.sub(" ", folded).strip(" ")


def _fold_to_fixed_point(text: str) -> str:
    current = unicodedata.normalize("NFKC", text)

    for _ in range(_MAX_FOLDING_ROUNDS):
        folded = unicodedata.normalize("NFKC", current.casefold())

        if folded == current:
            return current

        current = folded

    raise ValueError("case folding and NFKC did not reach a fixed point")
