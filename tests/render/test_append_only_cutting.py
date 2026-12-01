"""The append-only renderer: a last step that exceeds the budget alone has its documents cut down."""

from __future__ import annotations

from collections.abc import Sequence

from helpers import rendered_again

from limonium import Completion, Episode, Fetched, Harness, ManualClock, MemoryBlobStore, MemoryLog, Ports, TaskSpec
from limonium.accounting import ByteEstimate
from limonium.contract import Criteria
from limonium.render import AppendOnly

FOUND = "The harbour of Velmora was dredged in 1932."
LONG = "Filler sentence about nothing. " * 400 + FOUND + " More filler without the word." * 400
SHORT = "A short page about the harbour."
OUTPUT = "I will look it up.\n<search>Velmora harbour dredged</search>"
OPENING = "<open>https://example.org/long</open>"


class Corpus:
    name = "corpus@1"

    def search(self, query: str) -> Sequence[Fetched]:
        pages = {"https://example.org/long": LONG, "https://example.org/short": SHORT}

        return [Fetched(self.name, url, "example.org", text.encode()) for url, text in pages.items()]

    def fetch(self, url: str) -> Fetched:
        return Fetched(self.name, url, "example.org", LONG.encode())


def _episode(budget: int, question: str = "Which year?", output: str = OUTPUT) -> Episode:
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock())
    harness = Harness(search=Corpus(), renderer=AppendOnly(), fetch=Corpus(), context_tokens=budget)
    episode = Episode.open(TaskSpec("task-1", question, Criteria(0, 1)), ports, harness)

    episode.context()
    episode.step(Completion(text=output, model="model@1"))

    return episode


def test_long_documents_are_cut_down_around_the_words_searched_for_until_the_step_fits() -> None:
    head = ByteEstimate().count(_episode(100_000).context().split("\n--- Step 1 ---")[0])
    context = _episode(head + 400).context()

    assert ByteEstimate().count(context) <= head + 400
    assert OUTPUT in context and FOUND in context and SHORT in context
    assert LONG not in context and "[...]" in context


def test_a_step_that_searched_for_nothing_is_cut_down_around_the_words_of_the_question() -> None:
    asked = "When was the harbour of Velmora dredged?"
    head = ByteEstimate().count(_episode(100_000, asked, OPENING).context().split("\n--- Step 1 ---")[0])
    context = _episode(head + 400, asked, OPENING).context()

    assert FOUND in context and LONG not in context
    assert FOUND not in _episode(head + 400, "Which year?", OPENING).context()


def test_a_step_that_fits_is_shown_whole() -> None:
    assert LONG in _episode(100_000).context()


def test_a_step_that_was_cut_down_is_left_out_whole_once_another_step_follows() -> None:
    head = ByteEstimate().count(_episode(100_000).context().split("\n--- Step 1 ---")[0])
    episode = _episode(head + 400)

    episode.context()
    episode.step(Completion(text="Second thoughts.", model="model@1"))
    context = episode.context()

    assert "(1 earlier steps are not shown.)\n\n--- Step 2 ---\nSecond thoughts.\n" in context
    assert FOUND not in context


def test_a_context_with_documents_cut_down_can_be_rendered_again_from_the_log() -> None:
    head = ByteEstimate().count(_episode(100_000).context().split("\n--- Step 1 ---")[0])
    episode = _episode(head + 400)
    episode.context()
    pairs = rendered_again(episode.kernel.entries(), episode.kernel.blobs, AppendOnly())

    assert len(pairs) == 2 and all(recorded == again for recorded, again in pairs)
