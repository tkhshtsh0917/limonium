"""How the index and a query are split into terms."""

from __future__ import annotations

import re
from enum import StrEnum


class Tokenizer(StrEnum):
    """How the index splits text into terms: words, for languages written with spaces, or trigrams, as for Japanese."""

    WORDS = "unicode61"
    TRIGRAMS = "trigram"


_RUN = re.compile(r"\w+")


def terms_of(query: str, tokenizer: Tokenizer) -> list[str]:
    """Return the terms ``query`` is searched for: its words, or every three characters in a row within a word."""
    runs = _RUN.findall(query)

    if tokenizer is Tokenizer.WORDS:
        return sorted(set(runs))

    return sorted({run[start : start + 3] for run in runs for start in range(len(run) - 2)})
