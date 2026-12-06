"""How a store is asked to write a key only if it is new, and how its answers are read."""

from __future__ import annotations

import threading
from enum import Enum
from typing import Any

# Answers of a store: the key is there already; another conditional write of it is under way; it is missing.
PRECONDITION_FAILED = frozenset({"PreconditionFailed", "412"})
CONFLICT = frozenset({"ConditionalRequestConflict", "409"})
NOT_FOUND = frozenset({"NoSuchKey", "NotFound", "404"})

_GCS_EVENT = "before-sign.s3.PutObject"
_GCS_HOOK = "limonium-gcs-generation-match"
# Whether the write this thread is sending is one that must find its key new.
_conditional = threading.local()


class Dialect(Enum):
    """The way a store takes the condition that a key be new."""

    S3 = "s3"
    """``If-None-Match: *``: Amazon S3, Cloudflare R2 and the stores that follow S3."""

    GCS = "gcs"
    """``x-goog-if-generation-match: 0``: Google Cloud Storage through its XML API."""


class UnsupportedStore(Exception):
    """A store wrote a key that was there already, where the condition said not to."""


def put_if_new(client: Any, dialect: Dialect, bucket: str, key: str, data: bytes) -> None:
    """Write ``data`` under ``key`` on the condition that nothing is there.

    Raises:
        botocore.exceptions.ClientError: with the store's answer, when it refuses.
    """
    if dialect is Dialect.S3:
        client.put_object(Bucket=bucket, Key=key, Body=data, IfNoneMatch="*")
        return

    # The request is signed in this thread, where the flag tells the hook to add the header to it alone.
    _conditional.active = True

    try:
        client.put_object(Bucket=bucket, Key=key, Body=data)
    finally:
        _conditional.active = False


def prepare_client(client: Any, dialect: Dialect) -> None:
    """Make ``client`` ready for the conditional writes of ``dialect``.

    boto3 has no parameter for the header of GCS: a hook adds it to the writes `put_if_new` sends, and
    to no other. It is registered once on each client, however many stores share it.
    """
    if dialect is Dialect.GCS:
        client.meta.events.register(_GCS_EVENT, _generation_zero, unique_id=_GCS_HOOK)


def code_of(error: Any) -> str:
    """Return the code of the store's answer in ``error``, a ``ClientError``."""
    return str(error.response.get("Error", {}).get("Code", ""))


def _generation_zero(request: Any, **_: Any) -> None:
    if getattr(_conditional, "active", False):
        request.headers["x-goog-if-generation-match"] = "0"
