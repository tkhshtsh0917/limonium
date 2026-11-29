"""Text normalization for identity and for matching quotes against stored text."""

from __future__ import annotations

import re
import unicodedata

# NFKC and case folding are defined by the Unicode data of the runtime. Assigned characters keep their
# normalization across versions; a code point that is assigned later may normalize differently.
UNICODE_VERSION = unicodedata.unidata_version

# The 25 characters with the Unicode White_Space property, written out so that the rule does not depend
# on what one language's standard library calls whitespace.
WHITE_SPACE = (
    "\u0009\u000a\u000b\u000c\u000d\u0020\u0085\u00a0\u1680"
    "\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a"
    "\u2028\u2029\u202f\u205f\u3000"
)

_WHITE_SPACE_RUN = re.compile(f"[{re.escape(WHITE_SPACE)}]+")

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
    return _WHITE_SPACE_RUN.sub(" ", fold_v1(text)).strip(" ")


def fold_v1(text: str) -> str:
    """Fold compatibility forms and case, leaving white space as it is: the first half of `norm_v1`.

    Raises:
        ValueError: if folding does not reach a fixed point.
    """
    current = unicodedata.normalize("NFKC", text)

    for _ in range(_MAX_FOLDING_ROUNDS):
        folded = unicodedata.normalize("NFKC", current.casefold())

        if folded == current:
            return current

        current = folded

    raise ValueError("case folding and NFKC did not reach a fixed point")
