"""The episode: documents are opened by their URL."""

from __future__ import annotations

from episode_setup import open_episode, rejections, take, types

from limonium.contract import OpType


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
