"""The tools over a fixed corpus: a search ranked by BM25 in SQLite's FTS5, and a fetch by URL."""

from __future__ import annotations

import sqlite3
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

    Raises:
        ValueError: if a URL occurs twice, or ``k`` is not positive.
    """

    def __init__(
        self, name: str, documents: Iterable[Document], k: int = 5, tokenizer: Tokenizer = Tokenizer.WORDS
    ) -> None:
        if k < 1:
            raise ValueError(f"a search returns at least one document, not {k}")

        self._documents = _by_url(documents)
        self._k, self._tokenizer = k, tokenizer
        self.name = f"{name}+fts5@{sqlite3.sqlite_version}+{tokenizer.value}+k{k}"
        self._index = sqlite3.connect(":memory:", check_same_thread=False)
        self._index.execute(
            f"CREATE VIRTUAL TABLE corpus USING fts5(url UNINDEXED, body, tokenize='{tokenizer.value}')"
        )
        self._index.executemany("INSERT INTO corpus VALUES (?, ?)", [(d.url, d.text) for d in self._documents.values()])

    def search(self, query: str) -> Sequence[Fetched]:
        """Return the documents for ``query``. A query without a term that the index can match returns none."""
        terms = terms_of(query, self._tokenizer)

        if not terms:
            return []

        # Every term is quoted, so that nothing in a query is read as FTS5 syntax.
        expression = " OR ".join('"' + term.replace('"', '""') + '"' for term in terms)
        rows = self._index.execute(
            "SELECT url FROM corpus WHERE corpus MATCH ? ORDER BY bm25(corpus), url LIMIT ?", (expression, self._k)
        )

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
