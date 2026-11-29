"""Who an op is recorded for: the kind of an actor, read off its name."""

from __future__ import annotations

from ..vocabulary import ActorKind
from .errors import OpValidationError

_ACTORS_WITHOUT_NAME = frozenset({ActorKind.KERNEL, ActorKind.USER})


def actor_kind(actor: str) -> ActorKind:
    """Return the kind of ``actor``.

    Raises:
        OpValidationError: if the kind is unknown, a kernel or user actor carries a name, or another
            kind lacks one.
    """
    head, separator, name = actor.partition(":")

    try:
        kind = ActorKind(head)
    except ValueError as error:
        raise OpValidationError(f"unknown actor kind in {actor!r}") from error

    if kind in _ACTORS_WITHOUT_NAME and separator:
        raise OpValidationError(f"the actor {head!r} takes no name, got {actor!r}")

    if kind not in _ACTORS_WITHOUT_NAME and not name:
        raise OpValidationError(f"the actor kind {head!r} needs a name, got {actor!r}")

    return kind
