"""Ports: what the kernel needs from the outside, stated without saying how it is provided."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from .contract import CanonicalValue, Entry, State


class BlobNotFound(KeyError):
    """A blob was asked for that the store does not hold."""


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


class Clock(Protocol):
    """A source of the current time. Time is recorded, and never used to compute state."""

    def now_ms(self) -> int:
        """Return the current time as Unix milliseconds (UTC)."""
        ...


class BlobStore(Protocol):
    """Immutable byte strings, each identified by the SHA-256 digest of its content."""

    def put(self, data: bytes) -> str:
        """Store ``data`` and return its identifier. Storing the same content again changes nothing."""
        ...

    def get(self, blob: str) -> bytes:
        """Return the content of ``blob``.

        Raises:
            BlobNotFound: if the store does not hold it.
        """
        ...

    def __contains__(self, blob: str) -> bool: ...


class Log(Protocol):
    """The append-only log of one task. The kernel checks what is appended; a log only keeps it."""

    def append(self, entry: Entry) -> None:
        """Add ``entry`` at the end."""
        ...

    def entries(self) -> Sequence[Entry]:
        """Return every entry so far, in order."""
        ...

    def fork(self) -> Log:
        """Return a log that starts with the entries so far and grows independently of this one."""
        ...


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


@dataclass(frozen=True, slots=True)
class TaskView:
    """What a renderer may look at: the state of a task, its log so far, and its blobs.

    `exhausted` holds the open questions whose search was found to have run dry.
    """

    state: State
    entries: Sequence[Entry]
    blobs: BlobStore
    exhausted: frozenset[str] = frozenset()


class Exhaustion(Protocol):
    """Tells for which questions the search has run dry. The same view and steps give the same answer."""

    @property
    def name(self) -> str:
        """The detector's name and version, as in ``rate@0``."""
        ...

    def exhausted(self, view: TaskView, step: int, max_steps: int) -> frozenset[str]:
        """Return the open questions found exhausted as step ``step`` of at most ``max_steps`` begins."""
        ...


@dataclass(frozen=True, slots=True)
class Rendered:
    """A context for the model, with an estimate of its length in tokens.

    `memo` is what the renderer wants to find again at its next render. It is recorded with the
    view, so a renderer that remembers something is still a function of the log.
    """

    text: str
    tokens: int
    memo: CanonicalValue | None = None


class Renderer(Protocol):
    """Builds the context a model sees from a task. The same view and budget give the same text."""

    @property
    def name(self) -> str:
        """The renderer's name and version, as in ``ledger@0``."""
        ...

    def render(self, view: TaskView, budget: int) -> Rendered:
        """Return the context for ``view`` within ``budget`` tokens."""
        ...
