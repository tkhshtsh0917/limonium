"""What reaches outside: fetched documents, the tools that search and fetch, text extraction and token counting."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


class SourceNotFound(LookupError):
    """A tool was asked for a URL it has nothing for."""


@dataclass(frozen=True, slots=True)
class Fetched:
    """What a tool brought back from one URL.

    `tool` is the tool's name and version, as in ``fetch@1``. `site` is the unit in which sources are
    counted as independent; the tool decides it. `fetched_at` is the tool's own time of the fetch in
    Unix milliseconds, if it has one.
    """

    tool: str
    url: str
    site: str
    content: bytes
    http_status: int = 200
    wall_ms: int = 0
    fetched_at: int | None = None


class Extractor(Protocol):
    """Turns what was fetched into text. The same version gives the same text for the same bytes."""

    @property
    def name(self) -> str:
        """The extractor's name and version, as in ``plain@1``."""
        ...

    def extract(self, raw: bytes) -> bytes:
        """Return the text of ``raw`` in UTF-8."""
        ...


class TokenCounter(Protocol):
    """Says how many tokens a text is. The same version gives the same count for the same text."""

    @property
    def name(self) -> str:
        """The counter's name and version, as in ``bytes4@1``."""
        ...

    def count(self, text: str) -> int:
        """Return the number of tokens in ``text``."""
        ...


class SearchTool(Protocol):
    """Finds documents for a query. The documents come with their text, best first."""

    @property
    def name(self) -> str:
        """The tool's name and version, as in ``corpus@1``."""
        ...

    def search(self, query: str) -> Sequence[Fetched]:
        """Return the documents found for ``query``."""
        ...


class FetchTool(Protocol):
    """Gets the document at a URL."""

    @property
    def name(self) -> str:
        """The tool's name and version, as in ``fetch@1``."""
        ...

    def fetch(self, url: str) -> Fetched:
        """Return the document at ``url``.

        Raises:
            SourceNotFound: if there is nothing at that URL.
        """
        ...
