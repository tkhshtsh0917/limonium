"""Tools that return what a log holds, and the error of a replay that goes another way than its log."""

from __future__ import annotations

from collections import deque
from collections.abc import Sequence

from ..ports import Fetched, SourceNotFound


class ReplayError(ValueError):
    """A replay did not go the way the log says the task went."""


class _RecordedSearch:
    """A search tool that returns what the log says each search returned, in the order they were made."""

    def __init__(self, name: str, results: dict[str, deque[list[Fetched]]]) -> None:
        self.name = name
        self._results = results

    def search(self, query: str) -> Sequence[Fetched]:
        if not self._results[query]:
            raise ReplayError(f"the log holds no further search for {query!r}")

        return self._results[query].popleft()


class _RecordedFetch:
    """A fetch tool that returns what the log says each URL served, and nothing for a URL it does not name."""

    name = "replay@0"

    def __init__(self, documents: dict[str, deque[Fetched]]) -> None:
        self._documents = documents

    def fetch(self, url: str) -> Fetched:
        if not self._documents[url]:
            raise SourceNotFound(url)

        return self._documents[url].popleft()
