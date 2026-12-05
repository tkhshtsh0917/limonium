"""A search over a fixed corpus: ranked by BM25, ties broken by URL, and no query read as syntax."""

from __future__ import annotations

import sqlite3

import pytest
from corpus_setup import ENGLISH, JAPANESE

from limonium.corpus import CorpusFetch, CorpusSearch, Document, Tokenizer, terms_of
from limonium.ports import SourceNotFound


def _urls(search: CorpusSearch, query: str) -> list[str]:
    return [document.url for document in search.search(query)]


def test_the_documents_that_hold_the_terms_come_first_and_at_most_k_of_them() -> None:
    search = CorpusSearch("test@1", ENGLISH, k=2)

    assert _urls(search, "Hana Mori born")[0] == "https://people.example/mori"
    assert len(_urls(search, "Hana Mori Kyoto capital")) == 2
    assert _urls(search, "nothing like this") == []


def test_documents_that_rank_equally_come_in_the_order_of_their_urls() -> None:
    twins = [Document(f"https://twin.example/{name}", "the same words") for name in ("b", "a", "c")]

    assert _urls(CorpusSearch("twins@1", twins), "same words") == [
        "https://twin.example/a",
        "https://twin.example/b",
        "https://twin.example/c",
    ]


@pytest.mark.parametrize("query", ['"Hana', "Hana AND", "NEAR(Hana Mori)", "Mori*", "Hana) OR (", "-Kyoto"])
def test_nothing_in_a_query_is_read_as_syntax_of_the_index(query: str) -> None:
    assert "https://people.example/mori" in _urls(CorpusSearch("test@1", ENGLISH), query)


def test_japanese_is_searched_by_trigrams_and_a_query_need_not_be_split_by_spaces() -> None:
    search = CorpusSearch("ja@1", JAPANESE, tokenizer=Tokenizer.TRIGRAMS)

    assert _urls(search, "名古屋で生まれた人")[0] == "https://ja.example/mori"
    assert _urls(search, "府庁所在地")[0] == "https://ja.example/kyoto"
    assert terms_of("名古屋 生まれ", Tokenizer.TRIGRAMS) == ["名古屋", "生まれ"]
    assert _urls(search, "京都") == []


def test_the_name_says_what_can_change_the_results_and_the_documents_come_whole() -> None:
    search = CorpusSearch("test@1", ENGLISH, k=3)
    (found, *_) = search.search("Acme founded")

    assert search.name == f"test@1+fts5@{sqlite3.sqlite_version}+unicode61+k3"
    assert (found.tool, found.site, found.content) == (search.name, "acme.example", ENGLISH[0].text.encode())


def test_a_document_is_fetched_by_its_url_and_a_missing_one_is_not_found() -> None:
    fetch = CorpusFetch("test@1", ENGLISH)

    assert fetch.fetch("https://places.example/kyoto").content == ENGLISH[2].text.encode()

    with pytest.raises(SourceNotFound):
        fetch.fetch("https://nowhere.example/")


def test_a_corpus_holds_each_url_once_and_a_search_returns_something() -> None:
    with pytest.raises(ValueError, match="twice"):
        CorpusSearch("test@1", [ENGLISH[0], ENGLISH[0]])

    with pytest.raises(ValueError, match="at least one"):
        CorpusSearch("test@1", ENGLISH, k=0)

    with pytest.raises(ValueError, match="no site"):
        Document("no-host", "text")


TITLED = [
    Document("https://wiki.example/Acme", "It was founded in 1999 in Nagoya.", title="Acme"),
    Document("https://wiki.example/Toys", "Acme makes toys, and Acme sells them.", title="Toys"),
]


def test_a_document_is_found_by_its_title_but_only_its_text_is_returned() -> None:
    search = CorpusSearch("titled@1", TITLED)
    found = search.search("Acme founded")

    assert search.name == f"titled@1+fts5@{sqlite3.sqlite_version}+unicode61+k5+title1"
    assert found[0].url == "https://wiki.example/Acme"
    assert found[0].content == TITLED[0].text.encode()


def test_the_weight_of_a_title_decides_how_much_it_counts_against_the_text() -> None:
    def first(weight: float) -> str:
        return _urls(CorpusSearch("titled@1", TITLED, title_weight=weight), "Acme")[0]

    assert first(10) == "https://wiki.example/Acme"
    assert first(0) == "https://wiki.example/Toys"

    with pytest.raises(ValueError, match="weighs"):
        CorpusSearch("titled@1", TITLED, title_weight=-1)
