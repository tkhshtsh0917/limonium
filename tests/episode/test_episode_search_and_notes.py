"""The episode: searches and notes are carried out."""

from __future__ import annotations

from episode_setup import MODEL, NOTE, PAGE, open_episode, statuses, take, types
from helpers import fields

from limonium.contract import ClaimStatus, OpType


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
