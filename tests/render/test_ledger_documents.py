"""The ledger: how much of the documents of the last step is shown."""

from __future__ import annotations

from ledger_corpus import LONG_URL, PAGE, URL
from ledger_setup import open_episode, take

from limonium.accounting import ByteEstimate


def test_a_long_document_is_shown_around_the_words_that_were_searched_for() -> None:
    context = take(open_episode(), "<search>robots division</search>")
    last = context.split("\nLast step:\n")[1]

    assert "The robots division opened in 2012." in last
    assert last.count("[...]") == 2
    assert ByteEstimate().count(f"\nLast step:\n{last}") <= 8_000 * 40 // 100


def test_a_long_document_without_the_words_is_shown_from_its_beginning_as_far_as_its_share_goes() -> None:
    context = take(open_episode(), "<search>annual report</search>")
    last = f"\nLast step:\n{context.split(chr(10) + 'Last step:' + chr(10))[1]}"

    assert "This history starts in 1950. Nothing of note." in last
    assert last.endswith("[...]\n")
    assert 3_198 <= ByteEstimate().count(last) <= 3_200


def test_the_documents_of_a_step_share_what_the_step_may_show() -> None:
    context = take(open_episode(), "<search>annual reports</search>")
    last = f"\nLast step:\n{context.split(chr(10) + 'Last step:' + chr(10))[1]}"

    assert "This history starts in 1950. Nothing of note." in last
    assert "The second history. Nothing here." in last
    assert 3_196 <= ByteEstimate().count(last) <= 3_200


def test_a_short_document_leaves_its_share_to_a_long_one() -> None:
    context = take(open_episode(), "<search>company archive</search>")
    last = f"\nLast step:\n{context.split(chr(10) + 'Last step:' + chr(10))[1]}"

    assert f"Document {URL}\n{PAGE}\nDocument {LONG_URL}\n" in last
    assert 3_196 <= ByteEstimate().count(last) <= 3_200


def test_a_document_that_was_opened_is_shown_around_the_words_of_the_open_questions() -> None:
    episode = open_episode()
    context = take(
        episode, '<question parent="q1">When did the robots division open?</question>', f"<open>{LONG_URL}</open>"
    )

    assert "The robots division opened in 2012." in context.split("\nLast step:\n")[1]


def test_a_quote_from_a_part_that_was_not_shown_is_still_found() -> None:
    episode = open_episode()
    shown = take(episode, "<search>robots division</search>")
    context = take(episode, "<note>It starts in 1950.<support>This history starts in 1950.</support></note>")

    assert "This history starts in 1950." not in shown
    assert "c1 (supported, can be cited): It starts in 1950." in context


def test_a_step_without_documents_is_shown_whole_whatever_the_budget() -> None:
    thoughts = "Thinking it over. " * 50
    context = take(open_episode(budget=10), thoughts)

    assert context.endswith(f"\nLast step:\n{thoughts.strip()}\n")
