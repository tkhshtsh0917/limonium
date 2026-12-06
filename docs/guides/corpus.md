# Search a fixed corpus

`limonium.corpus` turns a fixed set of documents into a search tool and a fetch tool. A fixed corpus with a deterministic search keeps the search engine out of what is measured: the same documents, query and version of SQLite return the same documents in the same order.

```python
from limonium.corpus import CorpusFetch, CorpusSearch, Document, Tokenizer

documents = [
    Document(
        "https://example.org/bridge",
        "The Velmora bridge was opened in 1932.",
        title="Velmora bridge",
    ),
    Document("https://example.org/river", "The Velmora river floods in spring."),
]

search = CorpusSearch("velmora@1", documents, k=5)
fetch = CorpusFetch("velmora@1", documents)
harness = Harness(search=search, fetch=fetch, renderer=Ledger())
```

The search ranks by BM25 in the full-text index FTS5 of SQLite, which comes with Python's `sqlite3`. It returns the `k` documents that rank highest, best first and equal ones by URL.

| Option | What it does |
| --- | --- |
| `tokenizer` | `Tokenizer.WORDS` splits text into words, for languages written with spaces; `Tokenizer.TRIGRAMS` into trigrams, as for Japanese |
| `title_weight` | when documents carry the `title` of their page, the titles are indexed as a column of their own, weighed against the text by this weight, so a document is found by the name of its page even where its text does not say it. Only the text is returned and quoted |
| `site` of a `Document` | the unit in which sources count as independent; the host of the URL unless given |

The tool's name records the name of the corpus, the version of SQLite, the tokenizer, `k` and the weight of titles, since each of them can change the results. A replay needs the same.

Threads may share one search, which answers them one at a time. For searches that run side by side, build one search for each thread from the same documents.
