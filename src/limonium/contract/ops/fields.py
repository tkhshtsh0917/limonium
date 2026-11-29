"""Which check each kind of field gets: gathered from the modules that hold the checks."""

from __future__ import annotations

from collections.abc import Callable

from ..vocabulary import Field, FieldKind
from .lists import LIST_CHECKS
from .values import VALUE_CHECKS

FIELD_CHECKS: dict[FieldKind, Callable[[object, Field], None]] = {**VALUE_CHECKS, **LIST_CHECKS}
