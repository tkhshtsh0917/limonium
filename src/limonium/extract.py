"""Extractors: from fetched bytes to the text that quotes are anchored in."""

from __future__ import annotations


class PlainText:
    """Takes the bytes as UTF-8 text. Bytes that are not UTF-8 become the replacement character."""

    name = "plain@1"

    def extract(self, raw: bytes) -> bytes:
        """Return ``raw`` as valid UTF-8."""
        return raw.decode("utf-8", errors="replace").encode("utf-8")
