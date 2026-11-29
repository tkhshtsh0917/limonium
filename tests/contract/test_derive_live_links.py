"""Live quotes: the quotes of a claim that a source still serves."""

from __future__ import annotations

from derive_setup import CLAIM, OTHER_URL, URL
from logs import Log

from limonium.contract import live_links, live_url


def test_a_quote_is_live_at_the_url_that_serves_its_text() -> None:
    log = Log()
    claim = log.claim(CLAIM)
    text = log.document(URL, "page")
    span = log.anchor(claim, text)

    (live,) = live_links(log.state, claim)

    assert (live.link.span_id, live.url, live.verdict) == (span, URL, "entails")
    assert live_url(log.state, text) == URL


def test_a_quote_proposed_against_a_claim_stands_as_contradicting_it() -> None:
    log = Log()
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page"), "refute")

    assert [live.verdict for live in live_links(log.state, claim)] == ["contradicts"]


def test_a_judge_decides_what_a_live_quote_does() -> None:
    log = Log(required_tier=1)
    claim = log.claim(CLAIM)
    span = log.anchor(claim, log.document(URL, "page"))

    log.judge(claim, span, "neutral", tier=1)

    assert [live.verdict for live in live_links(log.state, claim)] == ["neutral"]


def test_live_quotes_come_in_the_order_they_were_anchored() -> None:
    log = Log()
    claim = log.claim(CLAIM)
    first = log.anchor(claim, log.document(OTHER_URL, "other page", site="other.example"))
    second = log.anchor(claim, log.document(URL, "page"), "refute")

    assert [live.link.span_id for live in live_links(log.state, claim)] == [first, second]
    assert [live.url for live in live_links(log.state, claim)] == [OTHER_URL, URL]


def test_a_quote_from_a_changed_source_is_not_live() -> None:
    log = Log()
    claim = log.claim(CLAIM)
    text = log.document(URL, "page")

    log.anchor(claim, text)
    log.fetch(URL, "rewritten page")
    log.invalidate(URL, "page", "rewritten page")

    assert live_links(log.state, claim) == ()
    assert live_url(log.state, text) is None


def test_a_quote_is_live_at_another_url_that_still_serves_its_text() -> None:
    log = Log()
    claim = log.claim(CLAIM)
    text = log.document(URL, "page")

    log.anchor(claim, text)
    log.fetch(OTHER_URL, "page", site="other.example")
    log.fetch(URL, "rewritten page")
    log.invalidate(URL, "page", "rewritten page")

    assert [live.url for live in live_links(log.state, claim)] == [OTHER_URL]
    assert live_url(log.state, text) == OTHER_URL


def test_a_text_that_was_never_extracted_has_no_live_url() -> None:
    assert live_url(Log().state, "0" * 64) is None
