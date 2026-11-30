"""The guide: what it shows a model can be read, and its example ends a task when it is carried out."""

from __future__ import annotations

from collections.abc import Sequence

from limonium import Completion, Episode, Fetched, Harness, ManualClock, MemoryBlobStore, MemoryLog, Ports, TaskSpec
from limonium.contract import Criteria, OpType, QuoteLimits
from limonium.parse import Answer, Close, DeadEnd, Guess, NewQuestion, Note, Open, Retract, Search, parse
from limonium.render import AppendOnly, guide

GUIDE = guide(QuoteLimits())
SHOWN = [line.strip() for line in GUIDE.splitlines() if line.strip().startswith("<")]
QUESTION = "When was the Velmora bridge opened?"
DOCUMENT = "The Velmora bridge was opened in 1932, after four years of work."


class Archive:
    """A search tool that finds the one document of the example, whatever it is asked."""

    name = "archive@1"

    def search(self, query: str) -> Sequence[Fetched]:
        return [Fetched(self.name, "https://example.org/bridge", "example.org", DOCUMENT.encode())]


def test_every_line_the_guide_shows_reads_as_the_element_it_stands_for() -> None:
    proposals = [parse(line) for line in SHOWN]

    assert [type(proposal) for (proposal,) in proposals] == [
        *(Search, Open, Note, Note, NewQuestion, Close, Retract, Guess, DeadEnd, Answer),
        *(Search, Note, Answer),
    ]


def test_the_guide_shows_that_several_claims_are_separated_by_spaces() -> None:
    shown = [proposal for line in SHOWN for proposal in parse(line)]

    assert Close("q2", ("c1", "c2")) in shown
    assert Answer("ANSWER", ("c1", "c2")) in shown
    assert "separated by spaces" in GUIDE


def test_the_example_of_the_guide_ends_its_task_when_it_is_carried_out() -> None:
    search, note, answer = SHOWN[-3:]
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock())
    episode = Episode.open(TaskSpec("task-1", QUESTION, Criteria(0, 1)), ports, Harness(Archive(), AppendOnly()))

    for output in (search, f"{note}\n{answer}"):
        episode.context()
        episode.step(Completion(text=output, model="model@1"))

    committed = episode.kernel.state.answer

    assert QUESTION in GUIDE and DOCUMENT in " ".join(GUIDE.split())
    assert committed is not None and ports.blobs.get(committed.answer_blob) == b"1932"
    assert not [entry for entry in episode.kernel.entries() if entry.op.type is OpType.PROPOSAL_REJECTED]
