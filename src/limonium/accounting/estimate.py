"""A token counter that needs no tokenizer."""

from __future__ import annotations


class ByteEstimate:
    """Counts a token for every four bytes of UTF-8, rounded up. Rough, cheap and the same everywhere."""

    name = "bytes4@1"

    def count(self, text: str) -> int:
        """Return the estimated number of tokens in ``text``."""
        return -(-len(text.encode("utf-8", errors="replace")) // 4)
