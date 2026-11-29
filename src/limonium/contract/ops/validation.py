"""Checking an op against the vocabulary: who records it, which fields it has, and what its rules ask."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import TYPE_CHECKING

from ..canonical import CanonicalEncodingError, CanonicalValue
from ..vocabulary import OpSpec
from .actors import actor_kind
from .errors import OpValidationError
from .fields import FIELD_CHECKS
from .lists import require_increasing_digests
from .values import is_integer, is_list

if TYPE_CHECKING:
    from .model import Op


def check_envelope_of_op(op: Op, spec: OpSpec) -> None:
    """Raise unless the task, step, actor and cause of ``op`` are what its type allows."""
    if not isinstance(op.task, str) or not op.task:
        raise OpValidationError(f"{op.type}: task must be a non-empty string, got {op.task!r}")

    if not is_integer(op.step) or op.step < 0:
        raise OpValidationError(f"{op.type}: step must be a non-negative integer, got {op.step!r}")

    if not isinstance(op.actor, str):
        raise OpValidationError(f"{op.type}: actor must be a string, got {op.actor!r}")

    if actor_kind(op.actor) not in spec.actors:
        allowed = sorted(kind.value for kind in spec.actors)
        raise OpValidationError(f"{op.type}: the actor {op.actor!r} may not state this op; allowed: {allowed}")

    try:
        require_increasing_digests(op.cause)
    except ValueError as error:
        raise OpValidationError(f"{op.type}: cause: {error}") from error


def check_body(op: Op, spec: OpSpec) -> None:
    """Raise unless the body of ``op`` has the fields of its type, each with a value of its kind."""
    body = op.body

    if not isinstance(body, Mapping) or not all(isinstance(name, str) for name in body):
        raise OpValidationError(f"{op.type}: the body must be an object with string keys")

    known = {spec_field.name for spec_field in spec.fields}
    unknown = sorted(set(body) - known)

    if unknown:
        raise OpValidationError(f"{op.type}: unknown fields {unknown}")

    for spec_field in spec.fields:
        if spec_field.name not in body:
            if spec_field.required:
                raise OpValidationError(f"{op.type}: the field {spec_field.name!r} is missing")
            continue

        try:
            FIELD_CHECKS[spec_field.kind](body[spec_field.name], spec_field)
        except (ValueError, CanonicalEncodingError) as error:
            raise OpValidationError(f"{op.type}: field {spec_field.name!r}: {error}") from error


def frozen_value(value: object) -> CanonicalValue:
    """Copy a canonical value into a form that cannot be changed through the op."""
    if isinstance(value, Mapping):
        return MappingProxyType({name: frozen_value(item) for name, item in value.items()})

    if is_list(value):
        return tuple(frozen_value(item) for item in value)  # type: ignore[attr-defined]

    return value  # type: ignore[return-value]
