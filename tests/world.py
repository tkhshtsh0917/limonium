"""A small fixed world for tests that run tasks to the end: a corpus, tools over it, and scripted policies."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence

from limonium import (
    Completion,
    Episode,
    Exhaustion,
    Fetched,
    Harness,
    ManualClock,
    MemoryBlobStore,
    MemoryLog,
    Ports,
    Renderer,
    SourceNotFound,
    TaskSpec,
)
from limonium.contract import Criteria
from limonium.gates import WindowDetection
from limonium.render import Ledger

Policy = Callable[[str], Completion]

ACME = "https://acme.example/about"
MORI = "https://people.example/mori"
RIVAL = "https://rumours.example/acme"
DOCUMENTS = {
    ACME: "Acme Robotics was founded by Hana Mori in 1999. The company moved to Osaka in 2005.",
    MORI: "Hana Mori was born in Nagoya in 1960. She studied engineering in Kyoto.",
    RIVAL: "Some reports say Acme Robotics was founded by Ken Abe in 2001.",
    "https://places.example/osaka": "Osaka is a city in the Kansai region of Japan. It is known for its food.",
    "https://places.example/nagoya": "名古屋は愛知県の県庁所在地である。自動車産業で知られる。",
    "https://places.example/kyoto": "Kyoto was the capital of Japan for more than a thousand years.",
}


def _site(url: str) -> str:
    return url.split("/")[2]


class KeywordSearch:
    """Returns the two documents that hold the most words of the query, those of equal count by their URL."""

    name = "keywords@1"

    def search(self, query: str) -> Sequence[Fetched]:
        words = query.casefold().split()
        hits = {url: sum(word in text.casefold() for word in words) for url, text in DOCUMENTS.items()}
        best = sorted((url for url in hits if hits[url]), key=lambda url: (-hits[url], url))[:2]

        return [Fetched(self.name, url, _site(url), DOCUMENTS[url].encode()) for url in best]


class Library:
    """Fetches a document of the corpus by its URL."""

    name = "library@1"

    def fetch(self, url: str) -> Fetched:
        if url not in DOCUMENTS:
            raise SourceNotFound(url)

        return Fetched(self.name, url, _site(url), DOCUMENTS[url].encode())


def open_task(
    question: str,
    *parts: str,
    renderer: Renderer | None = None,
    exhaustion: Exhaustion | None = None,
    max_steps: int = 8,
    with_library: bool = True,
) -> tuple[Episode, Ports]:
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock())
    harness = Harness(
        search=KeywordSearch(),
        renderer=renderer or Ledger(),
        fetch=Library() if with_library else None,
        max_steps=max_steps,
        exhaustion=exhaustion or WindowDetection(),
    )

    return Episode.open(TaskSpec(f"task:{question}", question, Criteria(0, 1), parts=parts), ports, harness), ports


def scripted(outputs: Iterable[str]) -> Policy:
    """Return a policy that writes ``outputs`` one after another, whatever it is shown."""
    remaining = iter(outputs)

    return lambda context: Completion(text=next(remaining), model="script@1")


def drive(episode: Episode, policy: Policy) -> None:
    """Let ``policy`` carry the task forward until it ends."""
    while not episode.done:
        episode.step(policy(episode.context()))
