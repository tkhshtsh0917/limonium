"""Whole tasks recorded as logs, used where a test needs more than a fragment."""

from __future__ import annotations

from logs import Log
from op_examples import EXAMPLES

from limonium.contract import OpType

URL = "https://example.org/a"
OTHER_URL = "https://other.example/b"
# What makes the example of a model call a call of a helper: an adviser asked about a stop.
ADVICE = {"role": "helper", "purpose": "advice.stop"}


def story() -> Log:
    """A task that uses every op type the vocabulary has."""
    log = Log(required_tier=1)
    question = log.question("Who founded the company?")
    part = log.question("When was the company founded?", parent=question)

    log.next_step()
    log.record(OpType.MODEL_CALLED, "kernel", dict(EXAMPLES[OpType.MODEL_CALLED][1]))
    log.record(OpType.VIEW_RENDERED, "kernel", dict(EXAMPLES[OpType.VIEW_RENDERED][1]))
    query = log.issue("company founder", for_question=question)
    text = log.document(URL, "page", site="example.org")
    other_text = log.document(OTHER_URL, "other page", site="other.example")
    log.results(query, URL, OTHER_URL)

    log.next_step()
    founder = log.claim("The company was founded by X.", for_question=question)
    rival = log.claim("The company was founded by Y.", for_question=question)
    same = log.claim("X started the company.", key={"entity": "company", "attribute": "founder"})
    support = log.anchor(founder, text, "support")
    refutation = log.anchor(founder, other_text, "refute")
    log.anchor(rival, other_text, "support")
    log.record(OpType.PROPOSAL_REJECTED, "kernel", dict(EXAMPLES[OpType.PROPOSAL_REJECTED][1]))
    log.judge(founder, support, "entails", tier=2)
    log.judge(founder, refutation, "contradicts", tier=1)
    log.equate(founder, same)
    log.distinguish(founder, rival, tier=2)
    log.equate(rival, same)
    log.revoke(rival, same)
    log.resolve([founder, rival], kept=[founder])

    log.next_step()
    dead = log.issue("company founder Y", for_question=part)
    log.results(dead)
    log.dead_end(dead)
    hypothesis = log.hypothesis("The founder may have left in 2005.")
    log.lead(hypothesis)
    withdrawn = log.claim("The company has 40 employees.")
    log.retract(withdrawn)
    log.fetch(OTHER_URL, "corrected page", site="other.example")
    log.invalidate(OTHER_URL, "other page", "corrected page")
    log.close(part, "abandoned")
    log.close(question, by_claims=[founder])

    log.next_step()
    log.request_stop()
    log.record(OpType.MODEL_CALLED, "kernel", {**EXAMPLES[OpType.MODEL_CALLED][1], **ADVICE})
    log.veto()
    log.resume()
    log.request_stop()
    log.checkpoint()
    log.answer(founder)
    log.seal()

    return log
