"""The words to look for in a document: between spaces, and in Japanese by runs of one kind of character."""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from limonium import Completion, Episode, Fetched, Harness, ManualClock, MemoryBlobStore, MemoryLog, Ports, TaskSpec
from limonium.accounting import ByteEstimate
from limonium.contract import Criteria
from limonium.ports import Renderer
from limonium.render import AppendOnly, Ledger
from limonium.render.terms import words_of

FOUND = "松下幸之助は1989年に亡くなった。"
LONG = "これは関係のない文である。" * 600 + FOUND + "ここから先も関係がない。" * 600


def test_text_written_with_spaces_gives_the_words_between_them_as_they_stand() -> None:
    assert words_of(["Who founded the company?", "It's  a-b, x"]) == [
        "Who",
        "founded",
        "the",
        "company?",
        "It's",
        "a-b,",
        "x",
    ]


@pytest.mark.parametrize(
    ("text", "words"),
    [
        ("奥州市と酒田市はどちらも東北地方の都市ですか？", ["奥州市", "酒田市", "東北地方", "都市"]),
        ("IPodを製作している企業の本社所在地は？", ["IPod", "製作", "企業", "本社所在地"]),
        ("『ワイルド・スピード/スーパーコンボ』の監督は誰？", ["ワイルド", "スピード", "スーパーコンボ", "監督"]),
        ("佐々木さんは2009年に何をしたか", ["佐々木", "2009"]),
        ("ＦＦ１３の発売日 Final Fantasy", ["ＦＦ１３", "発売日", "Final", "Fantasy"]),
        ("ひらがなだけ", []),
        ("アと字とBと7を", []),
    ],
)
def test_a_stretch_with_kana_or_kanji_gives_its_runs_of_two_characters_or_more(text: str, words: list[str]) -> None:
    assert words_of([text]) == words


class Corpus:
    name = "corpus@1"

    def search(self, query: str) -> Sequence[Fetched]:
        return [Fetched(self.name, "https://example.org/long", "example.org", LONG.encode())]


@pytest.mark.parametrize("renderer", [Ledger(), AppendOnly()], ids=["ledger", "append_only"])
def test_a_long_document_is_cut_down_around_the_words_of_a_search_in_japanese(renderer: Renderer) -> None:
    def context(budget: int) -> str:
        ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock())
        harness = Harness(search=Corpus(), renderer=renderer, context_tokens=budget)
        episode = Episode.open(TaskSpec("task-1", "いつですか？", Criteria(0, 1)), ports, harness)

        episode.context()
        episode.step(Completion(text="<search>松下幸之助が亡くなったのは何年ですか</search>", model="model@1"))

        return episode.context()

    whole = context(1_000_000)
    cut = context(ByteEstimate().count(whole) - ByteEstimate().count(LONG) + 600)

    assert LONG in whole and LONG not in cut
    assert FOUND in cut
