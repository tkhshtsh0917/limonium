"""The error of a task on disk that cannot be written or read as it is."""

from __future__ import annotations


class StoredTaskError(Exception):
    """A task on disk does not agree with itself, or a write would change what was written before."""
