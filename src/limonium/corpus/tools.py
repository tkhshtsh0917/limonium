"""The tools over a fixed corpus: a search ranked by BM25 in SQLite's FTS5, and a fetch by URL."""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterable, Sequence

from ..ports import Fetched, SourceNotFound
from .documents import Document
from .terms import Tokenizer, terms_of


def _by_url(documents: Iterable[Document]) -> dict[str, Document]:
    table: dict[str, Document] = {}

    for document in documents:
        if document.url in table:
            raise ValueError(f"the corpus holds {document.url!r} twice")

        table[document.url] = document

    return table


class CorpusSearch:
    """Returns the ``k`` documents that rank highest for a query, best first and equal ones by URL.

    `name` names the corpus and its version, as in ``musique-dev@1``. The tool's own name adds the
    version of SQLite, the tokenizer and ``k``, since each of them can change the results.

    When a document has a title, the titles are indexed as a column of their own, weighed against the
    text by ``title_weight``, and the name adds ``+title`` and the weight. A corpus without titles is
    indexed, ranked and named as before titles could be given.

    Threads may share one search: it answers them one at a time. Searches that should run side by
    side need one search each, built from the same documents; they return the same documents.

    Raises:
        ValueError: if a URL occurs twice, ``k`` is not positive, or ``title_weight`` is negative.
    """

    def __init__(
        self,
        name: str,
        documents: Iterable[Document],
        k: int = 5,
        tokenizer: Tokenizer = Tokenizer.WORDS,
        title_weight: float = 1.0,
    ) -> None:
        if k < 1:
            raise ValueError(f"a search returns at least one document, not {k}")

        if title_weight < 0:
            raise ValueError(f"a title weighs nothing or more, not {title_weight}")

        self._documents = _by_url(documents)
        self._k, self._tokenizer = k, tokenizer
        self._titled = any(document.title for document in self._documents.values())
        self.name = f"{name}+fts5@{sqlite3.sqlite_version}+{tokenizer.value}+k{k}"
        self._rank = "bm25(corpus)"
        self._index = sqlite3.connect(":memory:", check_same_thread=False)
        self._lock = threading.Lock()

        if self._titled:
            self.name += f"+title{title_weight:g}"
            self._rank = f"bm25(corpus, 0, {title_weight!r}, 1.0)"

        self._build(tokenizer)

    def _build(self, tokenizer: Tokenizer) -> None:
        """Index the documents: the text alone, or the title and the text when the corpus has titles."""
        columns = "url UNINDEXED, title, body" if self._titled else "url UNINDEXED, body"
        rows = [(d.url, d.title, d.text) if self._titled else (d.url, d.text) for d in self._documents.values()]
        marks = ", ".join("?" * len(rows[0])) if rows else "?"

        self._index.execute(f"CREATE VIRTUAL TABLE corpus USING fts5({columns}, tokenize='{tokenizer.value}')")
        self._index.executemany(f"INSERT INTO corpus VALUES ({marks})", rows)

    def search(self, query: str) -> Sequence[Fetched]:
        """Return the documents for ``query``. A query without a term that the index can match returns none."""
        terms = terms_of(query, self._tokenizer)

        if not terms:
            return []

        # Every term is quoted, so that nothing in a query is read as FTS5 syntax.
        expression = " OR ".join('"' + term.replace('"', '""') + '"' for term in terms)

        # The one connection is not safe to use from two threads at once: their searches failed or came back mixed up.
        with self._lock:
            rows = self._index.execute(
                f"SELECT url FROM corpus WHERE corpus MATCH ? ORDER BY {self._rank}, url LIMIT ?", (expression, self._k)
            ).fetchall()

        return [_fetched(self.name, self._documents[url]) for (url,) in rows]


class CorpusFetch:
    """Returns the document of the corpus at a URL."""

    def __init__(self, name: str, documents: Iterable[Document]) -> None:
        self._documents = _by_url(documents)
        self.name = f"{name}+fetch@1"

    def fetch(self, url: str) -> Fetched:
        """Return the document at ``url``.

        Raises:
            SourceNotFound: if the corpus has no document at ``url``.
        """
        if url not in self._documents:
            raise SourceNotFound(url)

        return _fetched(self.name, self._documents[url])


def _fetched(tool: str, document: Document) -> Fetched:
    return Fetched(tool, document.url, document.site, document.text.encode("utf-8"))
