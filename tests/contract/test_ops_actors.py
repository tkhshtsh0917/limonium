"""Ops: the kind of an actor."""

from __future__ import annotations

import pytest

from limonium.contract import ActorKind, actor_kind


@pytest.mark.parametrize(
    ("actor", "kind"),
    [
        ("kernel", ActorKind.KERNEL),
        ("user", ActorKind.USER),
        ("policy:model@1", ActorKind.POLICY),
        ("judge:nli@2", ActorKind.JUDGE),
        ("tool:search@1", ActorKind.TOOL),
        ("tool:a:b", ActorKind.TOOL),
    ],
)
def test_the_kind_of_an_actor_is_the_part_before_the_first_colon(actor: str, kind: ActorKind) -> None:
    assert actor_kind(actor) == kind
