"""The configuration of a task: stored as a blob when the task is opened, and read back from it."""

from __future__ import annotations

import json

from ..contract import (
    CanonicalValue,
    QuoteLimits,
    State,
)
from ..ports import BlobStore
from .spec import TaskSpec


def quote_limits_of(state: State, blobs: BlobStore) -> QuoteLimits:
    """Return the limits on quotes that the task of ``state`` was opened with.

    Raises:
        BlobNotFound: if the task's configuration is not in ``blobs``.
    """
    config = json.loads(blobs.get(state.opening.config_hash))

    return QuoteLimits(**config["quote_limits"])


def config_value(spec: TaskSpec) -> dict[str, CanonicalValue]:
    """Return the configuration of a task as it is stored: the limits on its quotes and the caller's settings."""
    limits = spec.quote_limits

    return {
        "quote_limits": {"min_characters": limits.min_characters, "max_characters": limits.max_characters},
        "settings": spec.settings,
    }
