"""A task over a fixed corpus: the search and the fetch of the corpus are the tools of an episode."""

from __future__ import annotations

from corpus_setup import ENGLISH

from limonium import Completion, Episode, ManualClock, MemoryBlobStore, MemoryLog, Ports, TaskSpec
from limonium.contract import Criteria, OpType
from limonium.corpus import CorpusFetch, CorpusSearch
from limonium.episode import Harness, carry_out
from limonium.render import Ledger


def test_a_task_over_the_corpus_reaches_its_answer_and_records_the_tools_by_name() -> None:
    search, fetch = CorpusSearch("test@1", ENGLISH, k=2), CorpusFetch("test@1", ENGLISH)
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock())
    episode = Episode.open(
        TaskSpec("t", "Who founded Acme?", Criteria(0, 1)), ports, Harness(search, Ledger(), fetch, 3)
    )
    outputs = iter(
        [
            '<search question="q1">Acme founded</search><open>https://places.example/kyoto</open>',
            '<note question="q1" as="n">Hana Mori founded Acme.<support>founded by Hana Mori in 1999</support></note>'
            '<answer cites="n">Hana Mori</answer>',
        ]
    )

    carry_out(episode, lambda context: Completion(next(outputs), "script@1"))

    actors = {entry.op.actor for entry in episode.kernel.entries() if entry.op.type is OpType.SOURCE_FETCHED}

    assert episode.kernel.state.answer is not None
    assert actors == {f"tool:{search.name}", f"tool:{fetch.name}"}
