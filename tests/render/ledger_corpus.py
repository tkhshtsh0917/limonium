"""The corpus of the ledger tests: a few pages, the tools that serve them, and what a model writes about them."""

from __future__ import annotations

from collections.abc import Sequence

from limonium import Fetched, SourceNotFound

TASK = "task-1"
QUESTION = "Who founded the company?"
URL = "https://example.org/a"
PAGE = (
    "The company was founded by X in 1999. It moved to Osaka in 2005. "
    "X led the company until 2010. The company makes industrial robots."
)
RIVAL_URL = "https://example.com/c"
RIVAL_PAGE = "Some say the company was founded by Y in 2001, not by X."
LONG_URL = "https://example.net/history"
OTHER_LONG_URL = "https://example.net/second"
OFFICE_URL = "https://example.org/office"

LONG_PAGE = (
    "This history starts in 1950. "
    + "Nothing of note. " * 1_200
    + "The robots division opened in 2012."
    + " Nothing more." * 1_200
)

SEARCH = '<search question="q1">company founder</search>'
FOUNDER = '<note question="q1">X founded the company.<support>founded by X in 1999</support></note>'
PARTS = (
    '<question parent="q1">When was it founded?</question>'
    '<question parent="q1">Where is it now?</question>'
    '<question parent="q1">What does it make?</question>'
)
YEAR = '<note question="q2" as="n">It was founded in 1999.<support>founded by X in 1999</support></note><close question="q2" claims="n"/>'
PLACE = '<note question="q3" as="n">It is in Osaka.<support>moved to Osaka in 2005</support></note><close question="q3" claims="n"/>'
PRODUCT = '<note question="q4" as="n">It makes robots.<support>makes industrial robots</support></note><close question="q4" claims="n"/>'
YEAR_QUOTE = f'    "founded by X in 1999" ({URL})'


class Corpus:
    name = "corpus@1"

    def __init__(self) -> None:
        self._answers = {
            "company founder": [(URL, "example.org", PAGE)],
            "founder dispute": [(RIVAL_URL, "example.com", RIVAL_PAGE)],
            "robots division": [(LONG_URL, "example.net", LONG_PAGE)],
            "annual report": [(LONG_URL, "example.net", LONG_PAGE)],
            "company archive": [(URL, "example.org", PAGE), (LONG_URL, "example.net", LONG_PAGE)],
            "head office": [(OFFICE_URL, "example.org", "The head office\nis in Osaka since 2005.")],
            "annual reports": [
                (LONG_URL, "example.net", LONG_PAGE),
                (OTHER_LONG_URL, "example.net", "The second history. " + "Nothing here. " * 2_000),
            ],
        }

    def search(self, query: str) -> Sequence[Fetched]:
        return [Fetched(self.name, url, site, text.encode()) for url, site, text in self._answers.get(query, [])]


class Shelf:
    name = "shelf@1"

    def fetch(self, url: str) -> Fetched:
        if url != LONG_URL:
            raise SourceNotFound(url)

        return Fetched(self.name, url, "example.net", LONG_PAGE.encode())
