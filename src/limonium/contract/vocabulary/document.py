"""Looking a type of op up in the vocabulary, and writing the vocabulary out as a canonical value."""

from __future__ import annotations

from ..canonical import CanonicalValue
from ..version import CONTRACT_VERSION
from .choices import OpType
from .spec import Field, OpSpec
from .table import _SPECS

_SPEC_BY_TYPE = {spec.type: spec for spec in _SPECS}


def spec_of(op_type: OpType) -> OpSpec:
    """Return the rules for ``op_type``."""
    return _SPEC_BY_TYPE[op_type]


def vocabulary_document() -> CanonicalValue:
    """Render the whole vocabulary as a canonical value, for other implementations and for audits."""
    return {
        "contract": CONTRACT_VERSION,
        "ops": {spec.type.value: _spec_document(spec) for spec in _SPECS},
    }


def _spec_document(spec: OpSpec) -> CanonicalValue:
    return {
        "actors": sorted(kind.value for kind in spec.actors),
        "fields": [_field_document(field) for field in spec.fields],
        "identity": None if spec.identity is None else list(spec.identity),
        "actor_in_identity": spec.actor_in_identity,
        "rules": list(spec.rules),
    }


def _field_document(field: Field) -> CanonicalValue:
    return {
        "name": field.name,
        "kind": field.kind.value,
        "required": field.required,
        "choices": [str(choice) for choice in field.choices],
    }
