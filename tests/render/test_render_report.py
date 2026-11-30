"""The evolving report: the model's latest report and its last step stand in for the whole history."""

from __future__ import annotations

from end_to_end_cases import CASES
from world import ACME, open_task, scripted

from limonium import TaskView
from limonium.accounting import ByteEstimate
from limonium.contract import OpType, QuoteLimits
from limonium.gates import WindowDetection
from limonium.render import NO_GUIDE, REPORT_GUIDE, EvolvingReport, guide
from limonium.replay import replay
from limonium.trajectory import check_views

CASE = CASES[1]
OUTPUTS = [
    '<search question="q2">Acme Robotics founded</search><report>Nothing found yet.</report>',
    "<report>Hana Mori founded Acme, see c1.</report><think><report>a draft</report></think>"
    '<note question="q2">Hana Mori founded Acme Robotics.<support>founded by Hana Mori in 1999</support></note>',
    '<search question="q1">Hana Mori born</search>',
    '<close question="q2" claims="c1"/>',
]


def _contexts(renderer: EvolvingReport, outputs: list[str]) -> list[str]:
    episode, _ = open_task(CASE.question, *CASE.parts, renderer=renderer, max_steps=len(outputs) + 1)
    policy, contexts = scripted(outputs), []

    for _ in outputs:
        contexts.append(episode.context())
        episode.step(policy(contexts[-1]))

    return [*contexts, episode.context()]


def test_the_report_guide_asks_for_a_report_and_the_name_says_how_tokens_are_counted() -> None:
    assert REPORT_GUIDE.text(QuoteLimits()).startswith(guide(QuoteLimits()))
    assert "<report>REPORT</report>" in REPORT_GUIDE.text(QuoteLimits())
    assert EvolvingReport().name == "evolving_report@0+bytes4@1"
    assert EvolvingReport(guide=NO_GUIDE).name == "evolving_report@0+bytes4@1+guide:none"


def test_the_latest_report_outside_thinking_is_shown_and_kept_until_another_one_replaces_it() -> None:
    first, second, third, fourth, fifth = _contexts(EvolvingReport(), OUTPUTS)

    assert "\nReport:\n(no report yet)\n" in first and "q2: Who founded Acme Robotics?" in first
    assert "\nReport:\nNothing found yet.\n" in second
    assert "\nReport:\nHana Mori founded Acme, see c1.\n" in third and "a draft" not in third.split("Last step")[0]
    assert "Hana Mori founded Acme, see c1." in fourth and "Hana Mori founded Acme, see c1." in fifth


def test_the_claims_that_can_be_cited_are_named_under_the_report() -> None:
    first, second, third, *_ = _contexts(EvolvingReport(), OUTPUTS)

    assert "\nReport:\n(no report yet)\n\nClaims that can be cited now: none\n" in first
    assert "Nothing found yet.\n\nClaims that can be cited now: none\n\nLast step:\n" in second
    assert "see c1.\n\nClaims that can be cited now: c1\n\nLast step:\n" in third
    assert "the numbers of the claims you can cite" in REPORT_GUIDE.text(QuoteLimits())


def test_only_the_last_step_is_shown() -> None:
    *_, fifth = _contexts(EvolvingReport(), OUTPUTS)

    assert '<close question="q2" claims="c1"/>' in fifth
    assert "Acme Robotics founded</search>" not in fifth and ACME not in fifth


def test_a_report_proposes_nothing_and_a_task_written_with_reports_replays() -> None:
    episode, ports = open_task(CASE.question, *CASE.parts, renderer=EvolvingReport(), max_steps=len(OUTPUTS))
    policy = scripted(OUTPUTS)

    while not episode.done:
        episode.step(policy(episode.context()))

    entries = episode.kernel.entries()

    assert not [entry for entry in entries if entry.op.type is OpType.PROPOSAL_REJECTED]
    check_views(entries, ports.blobs, EvolvingReport(), WindowDetection())
    replay(entries, ports.blobs, EvolvingReport(), WindowDetection())


def test_the_documents_of_the_last_step_give_way_to_the_budget_and_nothing_else_does() -> None:
    episode, _ = open_task(CASE.question, *CASE.parts, renderer=EvolvingReport())
    episode.step(scripted(OUTPUTS)(episode.context()))
    kernel = episode.kernel
    view = TaskView(kernel.state, kernel.entries(), kernel.blobs)
    full = EvolvingReport().render(view, 100_000).text
    tight = EvolvingReport().render(view, ByteEstimate().count(full.split("\nLast step:")[0]) + 40).text

    assert "Acme Robotics was founded by Hana Mori in 1999." in full
    assert len(tight) < len(full) and tight.split("\nLast step:")[0] == full.split("\nLast step:")[0]
