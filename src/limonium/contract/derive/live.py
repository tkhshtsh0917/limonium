"""What is still served: the URL and the site of a text, and the quotes of a claim that are live."""

from __future__ import annotations

from dataclasses import dataclass

from ..criteria import ANCHOR_TIER
from ..state import Claim, Link, State
from ..vocabulary import Polarity, Verdict


@dataclass(frozen=True, slots=True)
class LiveLink:
    """A quote that a URL still serves: the link, that URL, and the verdict that decides the quote."""

    link: Link
    url: str
    verdict: str


@dataclass(frozen=True, slots=True)
class Evidence:
    """What one live link does to its claim, at which tier, decided at which position, by which site."""

    verdict: str
    tier: int
    decided_at: int
    site: str


_PROPOSED_VERDICT = {Polarity.SUPPORT: Verdict.ENTAILS, Polarity.REFUTE: Verdict.CONTRADICTS}


def live_url(state: State, text_blob: str) -> str | None:
    """Return the URL that serves ``text_blob`` now, or None if no URL serves it any more.

    A text found at several URLs is taken from the first that still serves it, in the order the text
    was extracted and fetched.
    """
    for raw_blob in state.texts.get(text_blob, ()):
        for url in state.raws.get(raw_blob, ()):
            if raw_blob not in state.sources[url].dead:
                return url

    return None


def live_site(state: State, text_blob: str) -> str | None:
    """Return the site that serves ``text_blob`` now, or None if no URL serves it any more.

    A text found at several URLs counts for one site: that of the URL it is taken from.
    """
    url = live_url(state, text_blob)

    return None if url is None else state.sources[url].site


def live_links(state: State, claim_id: str) -> tuple[LiveLink, ...]:
    """Return the quotes anchored to a claim that a URL still serves, in the order they were anchored.

    The verdict of a quote is the one that decides it: a judge's, and without one, what the quote
    was proposed as.
    """
    claim = state.claims[claim_id]
    found = []

    for link in claim.links:
        url = live_url(state, link.span.text_blob)

        if url is not None:
            found.append(LiveLink(link, url, _evidence_of(claim, link, state.sources[url].site).verdict))

    return tuple(found)


def live_contents(state: State, url: str) -> tuple[str, ...]:
    """Return the raw blobs that ``url`` was fetched with and is not known to have replaced."""
    source = state.sources.get(url)

    if source is None:
        return ()

    return tuple(raw_blob for raw_blob, urls in state.raws.items() if url in urls and raw_blob not in source.dead)


def live_evidence(state: State, claim: Claim) -> list[Evidence]:
    """Return what each quote of ``claim`` says about it, for the quotes whose text a source still serves."""
    evidence = []

    for link in claim.links:
        site = live_site(state, link.span.text_blob)

        if site is not None:
            evidence.append(_evidence_of(claim, link, site))

    return evidence


def _evidence_of(claim: Claim, link: Link, site: str) -> Evidence:
    judgments = [judgment for judgment in claim.judgments if judgment.span_id == link.span_id]

    if not judgments:
        return Evidence(_PROPOSED_VERDICT[Polarity(link.polarity)], ANCHOR_TIER, link.seq, site)

    deciding = max(judgments, key=lambda judgment: (judgment.tier, judgment.seq))

    return Evidence(deciding.verdict, deciding.tier, deciding.seq, site)
