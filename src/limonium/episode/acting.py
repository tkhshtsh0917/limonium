"""Carrying out what a model asks the tools for: a search, or a document to open."""

from __future__ import annotations

from ..calls import SEARCH_ADVICE
from ..contract import CanonicalValue, OpType, blob_id, query_id
from ..kernel import KERNEL
from ..parse import Open, Search
from ..ports import SourceNotFound
from .exchange import record_advice
from .harness import Repeats
from .names import ALREADY_SEARCHED, NO_SUCH_TOOL, SOURCE_NOT_FOUND
from .turn import Rejected, Turn


def search(proposal: Search, turn: Turn) -> None:
    """Issue a search, record the documents it returns, and record what it returned.

    Raises:
        Rejected: if the harness turns repeated searches down and the search returned before.
    """
    tool = turn.harness.search
    query = query_id(tool.name, proposal.query)

    if turn.harness.repeats is Repeats.TURNED_DOWN and _returned_before(query, turn):
        raise Rejected(ALREADY_SEARCHED, {"query": proposal.query})

    body: dict[str, CanonicalValue] = {"query_id": query, "text": proposal.query, "tool": tool.name}

    if proposal.question is not None:
        body["for_question"] = turn.question(proposal.question)

    _ask_for_advice(proposal.query, body.get("for_question"), turn)
    turn.propose(OpType.QUERY_ISSUED, body)

    started = turn.clock.now_ms()
    documents = tool.search(proposal.query)
    wall_ms = turn.clock.now_ms() - started
    results: list[CanonicalValue] = []

    for document in documents:
        turn.kernel.record_source(document)
        results.append({"url": document.url, "raw_blob": blob_id(document.content)})

    turn.kernel.record(OpType.QUERY_RETURNED, KERNEL, {"query_id": query, "results": results, "wall_ms": wall_ms})


def _returned_before(query: str, turn: Turn) -> bool:
    """Tell whether the task issued ``query`` before and got back what it returned.

    A search whose process stopped before it returned brought the task nothing, so it may be made again.
    """
    known = turn.kernel.state.queries.get(query)

    return known is not None and any(issue.returned is not None for issue in known.issues)


def _ask_for_advice(query: str, question: CanonicalValue | None, turn: Turn) -> None:
    """Record what the search adviser, if there is one, says about the search. It changes nothing."""
    adviser = turn.harness.advisers.search

    if adviser is not None:
        advice = adviser.advise(turn.view(), query, None if question is None else str(question))
        record_advice(turn.kernel, SEARCH_ADVICE, adviser.name, advice)


def open_source(proposal: Open, turn: Turn) -> None:
    """Fetch the document at a URL and record it.

    Raises:
        Rejected: if the harness has no tool that fetches, or the tool does not find the document.
    """
    tool = turn.harness.fetch

    if tool is None:
        raise Rejected(NO_SUCH_TOOL, {"url": proposal.url})

    try:
        document = tool.fetch(proposal.url)
    except SourceNotFound as error:
        raise Rejected(SOURCE_NOT_FOUND, {"url": proposal.url}) from error

    turn.kernel.record_source(document)
