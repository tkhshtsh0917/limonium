"""Standing: the status of claims and questions follows from the recorded facts and the criteria."""

from __future__ import annotations

from logs import Log

from limonium.contract import (
    ClaimStanding,
    ClaimStatus,
    QuestionStatus,
    citable_claims,
    claim_standings,
    live_links,
    live_url,
    question_standings,
)

URL = "https://example.org/a"
OTHER_URL = "https://other.example/b"
CLAIM = "The company was founded by X."
OTHER_CLAIM = "X started the company."
THIRD_CLAIM = "X is the founder."


def status_of(log: Log, claim: str) -> ClaimStatus:
    return claim_standings(log.state)[claim].status


def test_a_claim_without_a_quote_is_only_noted() -> None:
    log = Log()
    claim = log.claim(CLAIM)

    assert claim_standings(log.state)[claim] == ClaimStanding(ClaimStatus.NOTED)


def test_an_anchored_quote_supports_its_claim_when_no_judge_is_required() -> None:
    log = Log(required_tier=0)
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page"))

    assert claim_standings(log.state)[claim] == ClaimStanding(ClaimStatus.SUPPORTED, tier=0)


def test_an_anchored_quote_awaits_judgment_when_a_judge_is_required() -> None:
    log = Log(required_tier=1)
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page"))

    assert status_of(log, claim) is ClaimStatus.ANCHORED
    assert claim not in citable_claims(log.state)


def test_a_verdict_at_the_required_tier_makes_a_claim_citable() -> None:
    log = Log(required_tier=1)
    claim = log.claim(CLAIM)
    span = log.anchor(claim, log.document(URL, "page"))

    log.judge(claim, span, "entails", tier=1)

    assert claim_standings(log.state)[claim] == ClaimStanding(ClaimStatus.SUPPORTED, tier=1)
    assert citable_claims(log.state) == {claim}


def test_a_verdict_below_the_required_tier_leaves_a_claim_waiting() -> None:
    log = Log(required_tier=2)
    claim = log.claim(CLAIM)
    span = log.anchor(claim, log.document(URL, "page"))

    log.judge(claim, span, "entails", tier=1)

    assert status_of(log, claim) is ClaimStatus.ANCHORED


def test_a_verdict_overrides_the_proposed_polarity() -> None:
    log = Log(required_tier=1)
    claim = log.claim(CLAIM)
    span = log.anchor(claim, log.document(URL, "page"), "support")

    log.judge(claim, span, "contradicts")

    assert status_of(log, claim) is ClaimStatus.REFUTED


def test_the_higher_tier_decides_whatever_the_order() -> None:
    log = Log(required_tier=1)
    claim = log.claim(CLAIM)
    span = log.anchor(claim, log.document(URL, "page"))

    log.judge(claim, span, "entails", tier=2)
    log.judge(claim, span, "contradicts", tier=1)

    assert claim_standings(log.state)[claim] == ClaimStanding(ClaimStatus.SUPPORTED, tier=2)


def test_within_a_tier_the_later_verdict_decides() -> None:
    log = Log(required_tier=1)
    claim = log.claim(CLAIM)
    span = log.anchor(claim, log.document(URL, "page"))

    log.judge(claim, span, "entails")
    log.judge(claim, span, "contradicts")

    assert status_of(log, claim) is ClaimStatus.REFUTED


def test_a_neutral_verdict_neither_supports_nor_refutes() -> None:
    log = Log(required_tier=1)
    claim = log.claim(CLAIM)
    span = log.anchor(claim, log.document(URL, "page"))

    log.judge(claim, span, "neutral")

    assert status_of(log, claim) is ClaimStatus.ANCHORED


def test_support_and_refutation_together_make_a_claim_contested() -> None:
    log = Log()
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page"), "support")
    log.anchor(claim, log.document(OTHER_URL, "other page"), "refute")

    assert status_of(log, claim) is ClaimStatus.CONTESTED
    assert citable_claims(log.state) == frozenset()


def test_a_refutation_that_awaits_judgment_keeps_a_supported_claim_from_being_cited() -> None:
    log = Log(required_tier=1)
    claim = log.claim(CLAIM)
    support = log.anchor(claim, log.document(URL, "page"), "support")
    refutation = log.anchor(claim, log.document(OTHER_URL, "other page"), "refute")

    log.judge(claim, support, "entails")
    waiting = status_of(log, claim)
    log.judge(claim, refutation, "neutral")

    assert waiting is ClaimStatus.ANCHORED
    assert status_of(log, claim) is ClaimStatus.SUPPORTED


def test_support_that_awaits_judgment_keeps_a_claim_from_being_refuted() -> None:
    log = Log(required_tier=1)
    claim = log.claim(CLAIM)
    refutation = log.anchor(claim, log.document(URL, "page"), "refute")

    log.anchor(claim, log.document(OTHER_URL, "other page"), "support")
    log.judge(claim, refutation, "contradicts")

    assert status_of(log, claim) is ClaimStatus.ANCHORED


def test_two_quotes_from_one_site_are_one_source() -> None:
    log = Log(min_sources=2)
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page", site="example.org"))
    log.anchor(claim, log.document("https://example.org/b", "other page", site="example.org"))

    assert status_of(log, claim) is ClaimStatus.ANCHORED


def test_quotes_from_two_sites_are_two_sources() -> None:
    log = Log(min_sources=2)
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page", site="example.org"))
    log.anchor(claim, log.document(OTHER_URL, "other page", site="other.example"))

    assert status_of(log, claim) is ClaimStatus.SUPPORTED


def test_one_text_served_by_two_sites_is_one_source() -> None:
    log = Log(min_sources=2)
    claim = log.claim(CLAIM)
    text = log.document(URL, "page", site="example.org")

    log.fetch(OTHER_URL, "page", site="other.example")
    log.anchor(claim, text)
    log.anchor(claim, text)

    assert status_of(log, claim) is ClaimStatus.ANCHORED


def test_the_tier_of_support_is_the_highest_that_enough_sources_reach() -> None:
    log = Log(required_tier=1, min_sources=2)
    claim = log.claim(CLAIM)
    strong = log.anchor(claim, log.document(URL, "page", site="example.org"))
    weak = log.anchor(claim, log.document(OTHER_URL, "other page", site="other.example"))

    log.judge(claim, strong, "entails", tier=2)
    log.judge(claim, weak, "entails", tier=1)

    assert claim_standings(log.state)[claim] == ClaimStanding(ClaimStatus.SUPPORTED, tier=1)


def test_a_claim_goes_stale_when_its_source_changes() -> None:
    log = Log()
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page"))
    log.fetch(URL, "rewritten page")
    log.invalidate(URL, "page", "rewritten page")

    assert status_of(log, claim) is ClaimStatus.STALE


def test_a_stale_claim_recovers_when_a_quote_is_anchored_in_the_new_text() -> None:
    log = Log()
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page"))
    rewritten = log.document(URL, "rewritten page")
    log.invalidate(URL, "page", "rewritten page")
    log.anchor(claim, rewritten)

    assert status_of(log, claim) is ClaimStatus.SUPPORTED


def test_a_stale_claim_recovers_when_the_source_serves_the_old_content_again() -> None:
    log = Log()
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page"))
    log.fetch(URL, "rewritten page")
    log.invalidate(URL, "page", "rewritten page")
    log.invalidate(URL, "rewritten page", "page")

    assert status_of(log, claim) is ClaimStatus.SUPPORTED


def test_a_text_that_another_url_still_serves_stays_live() -> None:
    log = Log()
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page"))
    log.fetch(OTHER_URL, "page", site="other.example")
    log.fetch(URL, "rewritten page")
    log.invalidate(URL, "page", "rewritten page")

    assert status_of(log, claim) is ClaimStatus.SUPPORTED


def test_refuting_evidence_from_a_changed_source_no_longer_counts() -> None:
    log = Log()
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page"), "support")
    log.anchor(claim, log.document(OTHER_URL, "other page"), "refute")
    log.fetch(OTHER_URL, "corrected page")
    log.invalidate(OTHER_URL, "other page", "corrected page")

    assert status_of(log, claim) is ClaimStatus.SUPPORTED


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


def test_a_retracted_claim_is_retracted_whatever_supports_it() -> None:
    log = Log()
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page"))
    log.retract(claim)

    assert status_of(log, claim) is ClaimStatus.RETRACTED


def contested_claim(log: Log) -> str:
    claim = log.claim(CLAIM)

    log.anchor(claim, log.document(URL, "page"), "support")
    log.anchor(claim, log.document(OTHER_URL, "other page"), "refute")

    return claim


def test_a_ruling_that_keeps_a_claim_overrules_the_evidence_against_it() -> None:
    log = Log()
    claim = contested_claim(log)

    log.resolve([claim], kept=[claim])

    assert status_of(log, claim) is ClaimStatus.SUPPORTED


def test_a_ruling_that_drops_a_claim_overrules_the_evidence_for_it() -> None:
    log = Log()
    claim = contested_claim(log)

    log.resolve([claim], kept=[])

    assert status_of(log, claim) is ClaimStatus.REFUTED


def test_evidence_found_after_a_ruling_reopens_the_conflict() -> None:
    log = Log()
    claim = contested_claim(log)

    log.resolve([claim], kept=[claim])
    log.anchor(claim, log.document("https://third.example/c", "third page"), "refute")

    assert status_of(log, claim) is ClaimStatus.CONTESTED


def test_a_verdict_given_after_a_ruling_reopens_the_conflict() -> None:
    log = Log(required_tier=1)
    claim = log.claim(CLAIM)
    support = log.anchor(claim, log.document(URL, "page"), "support")
    refutation = log.anchor(claim, log.document(OTHER_URL, "other page"), "refute")

    log.judge(claim, support, "entails")
    log.judge(claim, refutation, "contradicts")
    log.resolve([claim], kept=[claim])
    log.judge(claim, refutation, "contradicts", tier=2)

    assert status_of(log, claim) is ClaimStatus.CONTESTED


def test_of_two_rival_claims_the_one_not_kept_is_refuted_even_without_a_quote_against_it() -> None:
    log = Log()
    kept = log.claim("The company was founded in 1999.")
    dropped = log.claim("The company was founded in 2001.")

    log.anchor(kept, log.document(URL, "page"))
    log.anchor(dropped, log.document(OTHER_URL, "other page"))
    log.resolve([kept, dropped], kept=[kept])

    assert status_of(log, kept) is ClaimStatus.SUPPORTED
    assert status_of(log, dropped) is ClaimStatus.REFUTED


def test_the_latest_ruling_on_a_claim_decides() -> None:
    log = Log()
    claim = contested_claim(log)

    log.resolve([claim], kept=[])
    log.resolve([claim], kept=[claim])

    assert status_of(log, claim) is ClaimStatus.SUPPORTED


def test_claims_found_to_be_the_same_share_their_evidence() -> None:
    log = Log()
    supported = log.claim(CLAIM)
    bare = log.claim(OTHER_CLAIM)

    log.anchor(supported, log.document(URL, "page"))
    log.equate(supported, bare)

    assert status_of(log, bare) is ClaimStatus.SUPPORTED


def test_sameness_carries_over_a_chain_of_claims() -> None:
    log = Log()
    supported, middle, bare = log.claim(CLAIM), log.claim(OTHER_CLAIM), log.claim(THIRD_CLAIM)

    log.anchor(supported, log.document(URL, "page"))
    log.equate(supported, middle)
    log.equate(middle, bare)

    assert status_of(log, bare) is ClaimStatus.SUPPORTED


def test_a_group_with_a_pair_found_to_differ_shares_nothing() -> None:
    log = Log()
    supported, middle, bare = log.claim(CLAIM), log.claim(OTHER_CLAIM), log.claim(THIRD_CLAIM)

    log.anchor(supported, log.document(URL, "page"))
    log.equate(supported, middle)
    log.equate(middle, bare)
    log.distinguish(supported, bare)

    assert status_of(log, middle) is ClaimStatus.NOTED
    assert status_of(log, bare) is ClaimStatus.NOTED
    assert status_of(log, supported) is ClaimStatus.SUPPORTED


def test_a_revoked_finding_of_sameness_shares_nothing() -> None:
    log = Log()
    supported = log.claim(CLAIM)
    bare = log.claim(OTHER_CLAIM)

    log.anchor(supported, log.document(URL, "page"))
    log.equate(supported, bare)
    log.revoke(supported, bare)

    assert status_of(log, bare) is ClaimStatus.NOTED


def test_sameness_found_again_after_a_revocation_counts() -> None:
    log = Log()
    supported = log.claim(CLAIM)
    bare = log.claim(OTHER_CLAIM)

    log.anchor(supported, log.document(URL, "page"))
    log.equate(supported, bare, tier=1)
    log.revoke(supported, bare)
    log.equate(supported, bare, tier=2)

    assert status_of(log, bare) is ClaimStatus.SUPPORTED


def test_a_finding_of_difference_at_a_higher_tier_overrides_sameness() -> None:
    log = Log()
    supported = log.claim(CLAIM)
    bare = log.claim(OTHER_CLAIM)

    log.anchor(supported, log.document(URL, "page"))
    log.distinguish(supported, bare, tier=2)
    log.equate(supported, bare, tier=1)

    assert status_of(log, bare) is ClaimStatus.NOTED


def test_sameness_found_below_the_required_tier_shares_nothing() -> None:
    log = Log(required_tier=2)
    supported = log.claim(CLAIM)
    bare = log.claim(OTHER_CLAIM)
    span = log.anchor(supported, log.document(URL, "page"))

    log.judge(supported, span, "entails", tier=2)
    log.equate(supported, bare, tier=1)

    assert status_of(log, supported) is ClaimStatus.SUPPORTED
    assert status_of(log, bare) is ClaimStatus.NOTED


def test_evidence_against_one_claim_counts_against_its_equals() -> None:
    log = Log()
    supported = log.claim(CLAIM)
    refuted = log.claim(OTHER_CLAIM)

    log.anchor(supported, log.document(URL, "page"), "support")
    log.anchor(refuted, log.document(OTHER_URL, "other page"), "refute")
    log.equate(supported, refuted)

    assert status_of(log, supported) is ClaimStatus.CONTESTED
    assert status_of(log, refuted) is ClaimStatus.CONTESTED


def test_a_retracted_claim_shares_no_evidence() -> None:
    log = Log()
    retracted = log.claim(CLAIM)
    bare = log.claim(OTHER_CLAIM)

    log.anchor(retracted, log.document(URL, "page"))
    log.equate(retracted, bare)
    log.retract(retracted)

    assert status_of(log, bare) is ClaimStatus.NOTED


def test_a_question_counts_the_queries_issued_for_it() -> None:
    log = Log()
    question = log.question("Who founded the company?")
    other = log.question("When was it founded?")

    log.issue("company founder", for_question=question)
    log.issue("founder of the company", for_question=question)
    log.issue("unrelated")

    standings = question_standings(log.state)

    assert standings[question].attempts == 2
    assert standings[other].attempts == 0
    assert standings[question].status is QuestionStatus.OPEN


def test_a_question_counts_the_steps_since_a_query_last_brought_something_new() -> None:
    log = Log()
    log.next_step()
    question = log.question("Who founded the company?")

    log.next_step()
    first = log.issue("company founder", for_question=question)
    log.results(first, URL, OTHER_URL)
    log.next_step()
    second = log.issue("founder of the company", for_question=question)
    log.results(second, URL)
    log.next_step()
    log.next_step()
    log.request_stop()

    assert question_standings(log.state)[question].steps_without_progress == 3


def test_a_question_without_progress_counts_from_the_step_it_was_opened() -> None:
    log = Log()
    log.next_step()
    log.next_step()
    question = log.question("Who founded the company?")
    log.next_step()
    log.request_stop()

    assert question_standings(log.state)[question].steps_without_progress == 1


def answered_question(log: Log) -> tuple[str, str]:
    question = log.question("Who founded the company?")
    claim = log.claim(CLAIM, for_question=question)

    log.anchor(claim, log.document(URL, "page"))
    log.close(question, by_claims=[claim])

    return question, claim


def test_a_question_closed_by_citable_claims_is_answered() -> None:
    log = Log()
    question, _ = answered_question(log)

    assert question_standings(log.state)[question].status is QuestionStatus.ANSWERED


def test_an_answered_question_is_unsettled_once_its_claim_is_retracted() -> None:
    log = Log()
    question, claim = answered_question(log)

    log.retract(claim)

    assert question_standings(log.state)[question].status is QuestionStatus.UNSETTLED


def test_an_unsettled_question_can_be_closed_again() -> None:
    log = Log()
    question, claim = answered_question(log)
    replacement = log.claim(OTHER_CLAIM, for_question=question)

    log.retract(claim)
    log.anchor(replacement, log.document(OTHER_URL, "other page"))
    log.close(question, by_claims=[replacement])

    assert question_standings(log.state)[question].status is QuestionStatus.ANSWERED


def test_an_abandoned_question_is_abandoned() -> None:
    log = Log()
    question = log.question("Who founded the company?")

    log.close(question, "abandoned")

    assert question_standings(log.state)[question].status is QuestionStatus.ABANDONED
