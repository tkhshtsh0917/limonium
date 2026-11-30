"""A fixed corpus as tools: a search ranked by BM25, and a fetch by URL.

The search uses the full-text index FTS5 of SQLite, which comes with Python's `sqlite3`. A fixed
corpus with a deterministic search keeps the search engine out of what is measured: the same
documents, query and version of SQLite return the same documents in the same order.
"""

from .documents import Document
from .terms import Tokenizer, terms_of
from .tools import CorpusFetch, CorpusSearch

__all__ = ["CorpusFetch", "CorpusSearch", "Document", "Tokenizer", "terms_of"]
