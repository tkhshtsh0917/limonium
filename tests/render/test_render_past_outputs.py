"""What the model wrote before, as a renderer shows it: without its thinking, unless asked to show it as written."""

from __future__ import annotations

import pytest
from ledger_setup import open_episode, take

from limonium.ports import Renderer
from limonium.render import AppendOnly, BeliefFreeform, EvolvingReport, Ledger, PastOutput

# What a model whose turn opens with empty thinking writes, with the marks of thinking written again further on.
WRITTEN = "<think>\n\n</think>\n\nIt may be in the history.<think>\n\n</think>\n\n<search>robots division</search>\n\n"
OUTSIDE = "It may be in the history.\n\n<search>robots division</search>"

RENDERERS = [
    (AppendOnly, "append_only@3", "append_only@2"),
    (Ledger, "ledger@2", "ledger@1"),
    (EvolvingReport, "evolving_report@1", "evolving_report@0"),
    (BeliefFreeform, "belief_freeform@1", "belief_freeform@0"),
]


def _context(renderer: Renderer) -> str:
    return take(open_episode(renderer), WRITTEN)


@pytest.mark.parametrize(("kind", "version", "_"), RENDERERS)
def test_a_renderer_shows_what_the_model_wrote_without_its_thinking(kind: type, version: str, _: str) -> None:
    renderer = kind()
    context = _context(renderer)

    assert renderer.name.startswith(version + "+")
    assert OUTSIDE in context
    assert "<think>\n\n</think>\n\nIt may be" not in context


@pytest.mark.parametrize(("kind", "_", "version"), RENDERERS)
def test_shown_as_written_a_renderer_keeps_its_former_version_and_context(kind: type, _: str, version: str) -> None:
    renderer = kind(past=PastOutput.AS_WRITTEN)

    assert renderer.name.startswith(version + "+")
    assert WRITTEN in _context(renderer)
