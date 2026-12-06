"""One search over a corpus shared by threads: each of them gets what it would get alone."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from limonium.corpus import CorpusSearch, Document

DOCUMENTS = [Document(f"https://pages.example/{i}", f"Page {i} names part {i} and group {i % 7}.") for i in range(2000)]
QUERIES = [f"part {i} group {i % 7}" for i in range(400)]


def _urls(search: CorpusSearch, queries: list[str]) -> list[list[str]]:
    return [[fetched.url for fetched in search.search(query)] for query in queries]


def test_threads_that_share_a_search_get_the_documents_a_search_alone_returns() -> None:
    search = CorpusSearch("test@1", DOCUMENTS, k=3)
    alone = _urls(search, QUERIES)
    shares = [QUERIES[i::8] for i in range(8)]

    with ThreadPoolExecutor(8) as pool:
        shared = list(pool.map(lambda queries: _urls(search, queries), shares))

    assert shared == [alone[i::8] for i in range(8)]
