"""Reading from a bucket: a range of an object, whether an object is there, and the keys below a prefix.

Each request is counted once it was answered, with what it answered or with the error the store
gave, under the name of its S3 operation.
"""

from __future__ import annotations

from typing import Any

from botocore.exceptions import ClientError

from ..accounting.storage import StoreCounts
from ..ports import ObjectNotFound
from .dialects import NOT_FOUND, code_of


def read_range(client: Any, bucket: str, full: str, start: int, end: int | None, counts: StoreCounts) -> bytes:
    """Return the bytes ``start`` to ``end`` of the object ``full``, reading only those.

    Raises:
        ObjectNotFound: if nothing is kept under ``full``.
    """
    if end == start:
        head(client, bucket, full, counts)
        return b""

    ranged = {} if start == 0 and end is None else {"Range": f"bytes={start}-{'' if end is None else end - 1}"}

    try:
        data = bytes(client.get_object(Bucket=bucket, Key=full, **ranged)["Body"].read())
    except ClientError as error:
        counts.add("GetObject")

        if code_of(error) in NOT_FOUND:
            raise ObjectNotFound(full) from None

        if code_of(error) != "InvalidRange":
            raise

        head(client, bucket, full, counts)  # The range starts past the end of an object that is there.
        return b""

    counts.add("GetObject", received=len(data))
    return data


def head(client: Any, bucket: str, full: str, counts: StoreCounts) -> None:
    """Return if the object ``full`` is there.

    Raises:
        ObjectNotFound: if it is not.
    """
    try:
        client.head_object(Bucket=bucket, Key=full)
    except ClientError as error:
        counts.add("HeadObject")

        if code_of(error) in NOT_FOUND:
            raise ObjectNotFound(full) from None
        raise

    counts.add("HeadObject")


def listed(client: Any, bucket: str, prefix: str, counts: StoreCounts) -> list[str]:
    """Return, in increasing order, every key of ``bucket`` that begins with ``prefix``, page by page.

    Raises:
        botocore.exceptions.ClientError: with the store's answer, if it refuses a page.
    """
    found: list[str] = []

    try:
        for page in client.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix):
            counts.add("ListObjectsV2")
            found.extend(item["Key"] for item in page.get("Contents", []))
    except ClientError:
        counts.add("ListObjectsV2")
        raise

    return sorted(found)
