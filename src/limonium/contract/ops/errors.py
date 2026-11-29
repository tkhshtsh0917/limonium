"""The error that says why something is not a valid op or entry."""

from __future__ import annotations


class OpValidationError(ValueError):
    """An op or a log entry breaks the contract."""
