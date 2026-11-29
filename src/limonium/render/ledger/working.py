"""The working part of a ledger: the open questions with their claims, the other claims, ideas and searches."""

from __future__ import annotations

from collections.abc import Sequence

from ...contract import (
    ClaimStatus,
    State,
    Verdict,
)
from .quotes import Quotes, choose_quotes
from .scene import Scene, section
from .setup import Setup
from .words import CLAIM_WORDS, NONE_OPEN, OPEN_WORDS, RUNNING_DRY, SIGNS


def working_part(setup: Setup, scene: Scene, concluded: set[str], quote_budget: int) -> str:
    """Return the working part: the open questions with their claims, the other claims, ideas and searches."""
    state = scene.state
    open_questions = scene.open_questions()
    withdrawn = [claim for claim, standing in scene.claims.items() if standing.status is ClaimStatus.RETRACTED]
    active = [claim for claim in state.claims if claim not in concluded and claim not in withdrawn]
    quotes = choose_quotes(setup, scene, active, open_questions, quote_budget)
    questions = [line for question in open_questions for line in _question_lines(scene, question, active, quotes)]
    others = [
        line
        for claim in active
        if state.claims[claim].for_question not in open_questions
        for line in _claim_lines(scene, claim, quotes[claim], "")
    ]

    if withdrawn:
        others.append("Withdrawn: " + ", ".join(scene.names[claim] for claim in withdrawn))

    ideas = [f"{scene.names[identifier]}: {idea.text}" for identifier, idea in state.hypotheses.items()]

    return "".join(
        [
            section("Open questions", questions or [NONE_OPEN]),
            section("Other claims", others),
            section("Ideas without a source", ideas),
            section("Searches so far", _search_lines(state)),
        ]
    )


def _question_lines(scene: Scene, question: str, active: Sequence[str], quotes: dict[str, Quotes]) -> list[str]:
    """Return an open question with what is known about it: whether it runs dry, its dead end, and its claims."""
    state = scene.state
    lines = [_question_line(scene, question)]

    if question in scene.view.exhausted:
        lines.append(RUNNING_DRY)

    if question in state.dead_ends:
        lines.append(f"  Dead end: {state.dead_ends[question].reason_text}")

    for claim in active:
        if state.claims[claim].for_question == question:
            lines.extend(_claim_lines(scene, claim, quotes[claim], "  "))

    return lines


def _question_line(scene: Scene, question: str) -> str:
    standing = scene.questions[question]
    words = OPEN_WORDS[standing.status]
    progress = f"searches: {standing.attempts}; steps without anything new: {standing.steps_without_progress}"

    return f"{scene.names[question]} ({words}; {progress}): {scene.state.questions[question].text}"


def _claim_lines(scene: Scene, claim: str, quotes: Quotes, indent: str) -> list[str]:
    words = CLAIM_WORDS[scene.claims[claim].status]
    lines = [f"{indent}{scene.names[claim]} ({words}): {scene.state.claims[claim].text}"]

    lines.extend(f"{indent}  {SIGNS[Verdict(live.verdict)]} {scene.quoted(live)}" for live in quotes.shown)

    if quotes.hidden:
        lines.append(f"{indent}  ({quotes.hidden} more quotes not shown)")

    return lines


def _search_lines(state: State) -> list[str]:
    lines = []

    for identifier, query in state.queries.items():
        returned = [issue.returned for issue in query.issues if issue.returned is not None]
        notes = [f"results: {returned[-1].n_results}, new: {returned[-1].n_new}"] if returned else []

        if len(query.issues) > 1:
            notes.append(f"searched {len(query.issues)} times")

        if identifier in state.dead_ends:
            notes.append(f"dead end: {state.dead_ends[identifier].reason_text}")

        lines.append(f"- {query.text} ({'; '.join(notes)})")

    return lines
