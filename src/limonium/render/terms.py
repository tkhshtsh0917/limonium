"""The words to look for in a document: those of a search or of a question.

Text written with spaces gives the words between them, as they stand. Japanese has no spaces, so a
stretch that holds kana or kanji gives its runs of one kind of character instead: kanji, katakana,
or letters and digits, two characters or more. Hiragana and punctuation only separate the runs.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

_KANA_OR_KANJI = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff]")
_KANJI = r"[\u3400-\u4dbf\u4e00-\u9fff\u3005\u3006\u30f6]{2,}"
_KATAKANA = r"[\u30a1-\u30fa\u30fc-\u30ff]{2,}"
_LETTERS_AND_DIGITS = r"[0-9A-Za-z\uff10-\uff19\uff21-\uff3a\uff41-\uff5a]{2,}"
_RUNS = re.compile(f"{_KANJI}|{_KATAKANA}|{_LETTERS_AND_DIGITS}")


def words_of(texts: Iterable[str]) -> list[str]:
    """Return the words of ``texts``, in their order."""
    words: list[str] = []

    for text in texts:
        for stretch in text.split():
            words += _RUNS.findall(stretch) if _KANA_OR_KANJI.search(stretch) else [stretch]

    return words
