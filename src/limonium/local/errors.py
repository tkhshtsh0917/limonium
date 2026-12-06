"""The errors of a task that cannot be written or read as it is, or that another writer has taken over."""

from __future__ import annotations


class StoredTaskError(Exception):
    """A task on disk does not agree with itself, or a write would change what was written before."""


class TaskTakenOver(StoredTaskError):
    """Another writer has taken the task over: a writer of an earlier epoch writes nothing more."""
