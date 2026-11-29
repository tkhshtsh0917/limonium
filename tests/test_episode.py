"""An episode: a model's output moves the task forward, and everything it does is in the log."""

from __future__ import annotations

from collections.abc import Sequence

import pytest
from helpers import fields

from limonium import (
    Completion,
    Episode,
    EpisodeError,
    Fetched,
    Harness,
    ManualClock,
    MemoryBlobStore,
    MemoryLog,
    Ports,
    Rendered,
    SourceNotFound,
    TaskSpec,
    TaskView,
)
from limonium.contract import (
    ClaimStatus,
    Criteria,
    OpType,
    QuestionStatus,
    blob_id,
    claim_standings,
    entry_line,
    fold,
    question_standings,
    state_hash,
)
from limonium.symbols import Symbols

START = 1_764_403_200_000
QUESTION = "Who founded the company?"
PAGE = "The company was founded by X in 1999. It moved to Osaka in 2005."
OTHER_PAGE = "X was born in Nagoya in 1960 and studied engineering."
MODEL = "model@1"


class Corpus:
    """A search tool over a fixed table of queries. Each search takes seven milliseconds."""

    name = "corpus@1"

    def __init__(self, clock: ManualClock) -> None:
        self._clock = clock
        self._answers = {
            "company founder": [("https://example.org/a", "example.org", PAGE)],
            "who is X": [
                ("https://other.example/x", "other.example", OTHER_PAGE),
                ("https://example.org/a", "example.org", PAGE),
            ],
        }

    def search(self, query: str) -> Sequence[Fetched]:
        self._clock.advance(7)

        return [Fetched(self.name, url, site, text.encode()) for url, site, text in self._answers.get(query, [])]


class Shelf:
    """A fetch tool that holds one document."""

    name = "shelf@1"

    def fetch(self, url: str) -> Fetched:
        if url != "https://other.example/x":
            raise SourceNotFound(url)

        return Fetched(self.name, url, "other.example", OTHER_PAGE.encode())


class Outline:
    """A renderer that lists the claims with their symbols and status, then every text fetched so far."""

    name = "outline@test"

    def render(self, view: TaskView, budget: int) -> Rendered:
        names = Symbols.of(view.state).names()
        standings = claim_standings(view.state)
        lines = [f"entries: {len(view.entries)}"]
        lines += [
            f"{names[claim]} [{standings[claim].status.value}] {view.state.claims[claim].text}"
            for claim in view.state.claims
        ]
        lines += [view.blobs.get(text_blob).decode() for text_blob in view.state.texts]
        text = "\n".join(lines)

        return Rendered(text, len(text) // 4)


def open_episode(*, max_steps: int = 8, with_shelf: bool = True) -> tuple[Episode, Ports]:
    clock = ManualClock(START)
    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=clock)
    spec = TaskSpec(task="task-1", question_text=QUESTION, criteria=Criteria(required_tier=0, min_sources=1))
    harness = Harness(
        search=Corpus(clock), renderer=Outline(), fetch=Shelf() if with_shelf else None, max_steps=max_steps
    )

    return Episode.open(spec, ports, harness), ports


def take(episode: Episode, *outputs: str) -> None:
    for output in outputs:
        episode.context()
        episode.step(Completion(text=output, model=MODEL, tokens_in=120, tokens_cached=80, tokens_out=30, wall_ms=900))


def types(episode: Episode, *, since: int = 0) -> list[OpType]:
    return [entry.op.type for entry in episode.kernel.entries()[since:]]


def rejections(episode: Episode) -> list[tuple[object, object]]:
    rejected = [entry.op for entry in episode.kernel.entries() if entry.op.type is OpType.PROPOSAL_REJECTED]

    return [(op.body["kind"], op.body["reason_code"]) for op in rejected]


def statuses(episode: Episode) -> list[ClaimStatus]:
    return [standing.status for standing in claim_standings(episode.kernel.state).values()]


NOTE = '<note as="n1">The company was founded by X.<support>founded by X in 1999</support></note>'


def test_an_episode_opens_with_the_question_of_its_task() -> None:
    episode, _ = open_episode()
    opened, question = episode.kernel.entries()
    versions = fields(opened.op)["versions"]

    assert (question.op.type, question.op.body["text"], question.op.step) == (OpType.QUESTION_OPENED, QUESTION, 0)
    assert (versions["parser"], versions["renderer"]) == ("tags@1", "outline@test")
    assert not episode.done


def test_asking_for_the_context_begins_a_step_and_records_what_was_rendered() -> None:
    episode, ports = open_episode()

    context = episode.context()
    rendered = episode.kernel.entries()[-1].op

    assert (rendered.type, rendered.step, rendered.body["renderer"]) == (OpType.VIEW_RENDERED, 1, "outline@test")
    assert rendered.body["view_hash"] == blob_id(context.encode())
    assert ports.blobs.get(blob_id(context.encode())) == context.encode()
    assert (rendered.body["tokens_est"], rendered.body["budget"]) == (len(context) // 4, 8_000)


def test_a_view_without_a_memo_records_none() -> None:
    episode, _ = open_episode()

    episode.context()

    assert "memo" not in episode.kernel.entries()[-1].op.body


def test_what_a_renderer_wants_to_find_again_is_recorded_with_the_view() -> None:
    class Remembering:
        name = "remembering@test"

        def render(self, view: TaskView, budget: int) -> Rendered:
            return Rendered("context", 2, memo={"entries": len(view.entries)})

    ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock(START))
    spec = TaskSpec(task="task-1", question_text=QUESTION, criteria=Criteria(required_tier=0, min_sources=1))
    episode = Episode.open(spec, ports, Harness(search=Corpus(ManualClock(START)), renderer=Remembering()))

    episode.context()

    assert fields(episode.kernel.entries()[-1].op)["memo"] == {"entries": 2}


def test_asking_for_the_context_twice_renders_once() -> None:
    episode, _ = open_episode()

    first = episode.context()
    second = episode.context()

    assert first == second
    assert types(episode).count(OpType.VIEW_RENDERED) == 1


def test_a_step_without_a_context_is_out_of_turn() -> None:
    episode, _ = open_episode()

    with pytest.raises(EpisodeError):
        episode.step(Completion(text="<answer>X</answer>", model=MODEL))


def test_a_step_records_the_call_with_what_went_in_and_what_came_out() -> None:
    episode, ports = open_episode()
    context = episode.context()

    episode.step(Completion(text="Thinking.", model=MODEL, tokens_in=120, tokens_cached=80, tokens_out=30, wall_ms=900))
    call = episode.kernel.entries()[-1].op

    assert (call.type, call.body["model"], call.body["role"]) == (OpType.MODEL_CALLED, MODEL, "policy")
    assert call.body["input_blob"] == blob_id(context.encode())
    assert ports.blobs.get(str(call.body["output_blob"])) == b"Thinking."
    assert (call.body["tokens_in"], call.body["tokens_cached"], call.body["tokens_out"]) == (120, 80, 30)


def test_a_search_stores_what_it_finds_and_records_the_results_in_order() -> None:
    episode, _ = open_episode()

    take(episode, '<search question="q1">who is X</search>')
    issued, *_, returned = episode.kernel.entries()[4:]

    assert types(episode, since=4) == [
        OpType.QUERY_ISSUED,
        OpType.SOURCE_FETCHED,
        OpType.TEXT_EXTRACTED,
        OpType.SOURCE_FETCHED,
        OpType.TEXT_EXTRACTED,
        OpType.QUERY_RETURNED,
    ]
    assert (issued.op.actor, issued.op.body["tool"]) == (f"policy:{MODEL}", "corpus@1")
    assert [result["url"] for result in fields(returned.op)["results"]] == [
        "https://other.example/x",
        "https://example.org/a",
    ]
    assert returned.op.body["wall_ms"] == 7


def test_the_next_context_shows_what_a_search_found() -> None:
    episode, _ = open_episode()

    take(episode, "<search>company founder</search>")

    assert PAGE in episode.context()


def test_a_note_with_a_quote_becomes_a_supported_claim() -> None:
    episode, _ = open_episode()

    take(episode, "<search>company founder</search>", NOTE)

    assert statuses(episode) == [ClaimStatus.SUPPORTED]
    assert "c1 [supported] The company was founded by X." in episode.context()


def test_an_answer_may_cite_a_claim_noted_in_the_same_output() -> None:
    episode, ports = open_episode()

    take(episode, "<search>company founder</search>", NOTE + '<answer cites="n1">X founded it.</answer>')
    answer = episode.kernel.state.answer

    assert episode.done
    assert answer is not None
    assert ports.blobs.get(answer.answer_blob) == b"X founded it."
    assert answer.cited == tuple(episode.kernel.state.claims)
    assert types(episode)[-3:] == [OpType.STOP_REQUESTED, OpType.ANSWER_COMMITTED, OpType.TASK_SEALED]


def test_an_answer_that_cites_a_claim_without_support_is_vetoed() -> None:
    episode, _ = open_episode()

    take(episode, '<note as="n1">The company was founded by X.</note><answer cites="n1">X founded it.</answer>')
    veto = episode.kernel.entries()[-1].op

    assert (veto.type, fields(veto)["reasons"]) == (OpType.STOP_VETOED, ["cited_not_citable"])
    assert not episode.done


def test_an_answer_that_cites_something_unknown_is_vetoed() -> None:
    episode, _ = open_episode()

    take(episode, '<answer cites="c9">X founded it.</answer>')
    veto = episode.kernel.entries()[-1].op

    assert (veto.type, fields(veto)["reasons"]) == (OpType.STOP_VETOED, ["unknown_reference"])


def test_an_answer_that_cites_nothing_is_accepted() -> None:
    episode, _ = open_episode()

    take(episode, "<answer>I could not find out.</answer>")

    assert episode.done
    assert episode.kernel.state.answer is not None


def test_what_follows_an_accepted_answer_is_recorded_as_rejected() -> None:
    episode, _ = open_episode()

    take(episode, "<answer>X founded it.</answer><search>company founder</search>")

    assert rejections(episode) == [("search", "after_answer")]
    assert OpType.QUERY_ISSUED not in types(episode)
    assert types(episode)[-1] is OpType.TASK_SEALED


def test_what_follows_a_vetoed_answer_is_carried_out() -> None:
    episode, _ = open_episode()

    take(episode, '<answer cites="c9">X founded it.</answer><search>company founder</search>')

    assert OpType.QUERY_ISSUED in types(episode)


def test_output_that_cannot_be_read_is_recorded_as_rejected() -> None:
    episode, _ = open_episode()

    take(episode, "<search>company founder")

    assert rejections(episode) == [("output", "malformed_element")]


def test_a_note_for_a_question_that_does_not_exist_is_rejected_whole() -> None:
    episode, _ = open_episode()

    take(
        episode,
        "<search>company founder</search>",
        '<note question="q7">The company was founded by X.<support>founded by X in 1999</support></note>',
    )

    assert rejections(episode) == [("note", "unknown_reference")]
    assert statuses(episode) == []


def test_a_name_given_in_one_output_means_nothing_in_the_next() -> None:
    episode, _ = open_episode()

    take(episode, "<search>company founder</search>", NOTE, '<answer cites="n1">X founded it.</answer>')
    veto = episode.kernel.entries()[-1].op

    assert (veto.type, fields(veto)["reasons"]) == (OpType.STOP_VETOED, ["unknown_reference"])


def test_closing_a_question_by_a_claim_without_support_is_recorded_as_rejected() -> None:
    episode, _ = open_episode()

    take(episode, "<note>The company was founded by X.</note>", '<close question="q1" claims="c1"/>')
    (question,) = question_standings(episode.kernel.state).values()

    assert rejections(episode) == [("close", "claims_not_citable")]
    assert question.status is QuestionStatus.OPEN


def test_output_that_is_not_valid_text_is_stored_and_read_with_the_damage_replaced() -> None:
    episode, ports = open_episode()

    take(episode, "<search>company \ud800 founder</search>")
    call = next(entry.op for entry in episode.kernel.entries() if entry.op.type is OpType.MODEL_CALLED)
    issued = next(entry.op for entry in episode.kernel.entries() if entry.op.type is OpType.QUERY_ISSUED)

    assert ports.blobs.get(str(call.body["output_blob"])) == b"<search>company ? founder</search>"
    assert issued.body["text"] == "company ? founder"


def test_a_quote_can_be_added_to_a_claim_by_its_symbol() -> None:
    episode, _ = open_episode()

    take(
        episode,
        "<search>company founder</search>",
        "<note>The company was founded by X.</note>",
        '<note claim="c1"><support>founded by X in 1999</support></note>',
    )

    assert statuses(episode) == [ClaimStatus.SUPPORTED]


def test_the_agenda_is_kept_through_the_output() -> None:
    episode, _ = open_episode()

    take(
        episode,
        "<search>company founder</search>",
        '<question parent="q1">When was the company founded?</question>'
        "<hypothesis>The founder may have left later.</hypothesis>"
        '<note question="q2">The company was founded in 1999.<support>founded by X in 1999</support></note>'
        "<note>The company moved to Kyoto.</note>",
        '<close question="q2" claims="c1"/><retract claim="c2">It moved to Osaka.</retract>'
        '<question>Where was X born?</question><dead_end question="q3">No source says.</dead_end><close question="q3"/>',
    )
    state = episode.kernel.state
    questions = [standing.status for standing in question_standings(state).values()]

    assert rejections(episode) == []
    assert questions == [QuestionStatus.OPEN, QuestionStatus.ANSWERED, QuestionStatus.ABANDONED]
    assert statuses(episode) == [ClaimStatus.SUPPORTED, ClaimStatus.RETRACTED]
    assert len(state.hypotheses) == len(state.dead_ends) == 1


def test_a_document_is_opened_by_its_url() -> None:
    episode, _ = open_episode()

    take(episode, "<open>https://other.example/x</open>")

    assert types(episode)[-2:] == [OpType.SOURCE_FETCHED, OpType.TEXT_EXTRACTED]
    assert episode.kernel.entries()[-2].op.actor == "tool:shelf@1"


def test_opening_a_url_that_leads_nowhere_is_recorded_as_rejected() -> None:
    episode, _ = open_episode()

    take(episode, "<open>https://example.org/missing</open>")

    assert rejections(episode) == [("open", "source_not_found")]


def test_opening_a_url_without_a_tool_for_it_is_recorded_as_rejected() -> None:
    episode, _ = open_episode(with_shelf=False)

    take(episode, "<open>https://other.example/x</open>")

    assert rejections(episode) == [("open", "no_such_tool")]


def test_an_episode_ends_without_an_answer_when_its_steps_run_out() -> None:
    episode, _ = open_episode(max_steps=2)

    take(episode, "<search>company founder</search>", "Still thinking.")

    assert episode.done
    assert episode.kernel.state.answer is None
    assert episode.kernel.step == 2


def test_nothing_is_asked_of_an_episode_that_has_ended() -> None:
    episode, _ = open_episode()
    take(episode, "<answer>X founded it.</answer>")

    with pytest.raises(EpisodeError):
        episode.context()

    with pytest.raises(EpisodeError):
        episode.step(Completion(text="More.", model=MODEL))


def test_a_fork_continues_from_the_same_context_on_its_own() -> None:
    episode, _ = open_episode()
    take(episode, "<search>company founder</search>")
    context = episode.context()
    fork = episode.fork()

    fork.step(Completion(text=NOTE + '<answer cites="n1">X founded it.</answer>', model=MODEL))
    episode.step(Completion(text="<note>The company moved to Osaka.</note>", model=MODEL))

    assert fork.done and not episode.done
    assert statuses(fork) == [ClaimStatus.SUPPORTED]
    assert statuses(episode) == [ClaimStatus.NOTED]
    assert types(fork).count(OpType.VIEW_RENDERED) == 2
    assert fork.kernel.entries()[: len(episode.kernel.entries()) - 2] == episode.kernel.entries()[:-2]
    assert context == fork.kernel.blobs.get(blob_id(context.encode())).decode()


def test_the_same_outputs_give_the_same_log_and_the_same_contexts() -> None:
    outputs = [
        "<search>company founder</search>",
        NOTE,
        '<search>who is X</search><answer cites="c1">X founded it.</answer>',
    ]
    first, _ = open_episode()
    second, _ = open_episode()

    take(first, *outputs)
    take(second, *outputs)

    assert [entry_line(entry) for entry in first.kernel.entries()] == [
        entry_line(entry) for entry in second.kernel.entries()
    ]
    assert state_hash(fold(first.kernel.entries())) == state_hash(second.kernel.state)
