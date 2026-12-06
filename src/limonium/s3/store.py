"""An `ObjectStore` in a bucket of an S3-compatible storage, below a prefix, over a boto3 client."""

from __future__ import annotations

from typing import Any

from botocore.exceptions import ClientError

from ..accounting.storage import StoreCounts
from ..ports import ObjectNotFound, object_key
from .dialects import CONFLICT, PRECONDITION_FAILED, Dialect, UnsupportedStore, code_of, prepare_client, put_if_new
from .reading import listed, read_range

# The key written when a store is opened, to see that it keeps the condition of a new key.
PROBE = "limonium/probe"
# AWS asks for a conditional write that met another under way to be sent again.
ATTEMPTS = 3


class S3ObjectStore:
    """Objects in ``bucket`` below ``prefix`` (empty, or ending in ``/``), through the boto3 S3 ``client``.

    Where to connect, how to sign in and how to retry are the client's settings. When ``check`` is
    true, opening writes `PROBE` twice with the condition that it be new, and refuses the store if
    the second write is not refused. With `Dialect.GCS`, the header is added through a hook on the
    client's events, to the conditional writes alone, so other stores and code may share the client.
    The requests the store sends are counted in ``counts`` under the names of their S3 operations:
    every write, answered or not, a write sent again after a conflict included, and every read and
    page of a listing that was answered, with what it answered or with an error. The retries of
    botocore itself are not seen, and are not counted.

    A conditional write whose answer was lost may be sent again by botocore and refused, as the key
    is there: the write it made itself. `put_new` then says that it was not written. Saving again
    finds the generation that was written; `limonium.local.take_over` and `limonium.local.tag_task`
    may fail though they wrote, which reading the task or the tag shows.

    Opening with ``check`` writes, so it needs leave to write; a reader with no such leave opens with
    ``check=False``. boto3 from 1.36 sends checksums with every upload, which some S3-compatible
    stores refuse: give their clients ``request_checksum_calculation="when_required"`` and
    ``response_checksum_validation="when_required"`` in their ``botocore.config.Config``.

    Raises:
        UnsupportedStore: if the store does not keep the condition of a new key.
        ValueError: if ``prefix`` is neither empty nor a key followed by ``/``.
    """

    def __init__(
        self,
        client: Any,
        bucket: str,
        prefix: str = "",
        dialect: Dialect = Dialect.S3,
        *,
        check: bool = True,
        counts: StoreCounts | None = None,
    ) -> None:
        if prefix and not (prefix.endswith("/") and _is_key(prefix[:-1])):
            raise ValueError(f"{prefix!r} is not a prefix: a key followed by '/'")

        self._client, self._bucket, self._prefix, self._dialect = client, bucket, prefix, dialect
        self.counts = StoreCounts() if counts is None else counts
        prepare_client(client, dialect)

        if check:
            self.put_new(PROBE, b"")

            if self.put_new(PROBE, b""):
                raise UnsupportedStore(f"{bucket}/{prefix}{PROBE} was written over: the store ignores the condition")

    def put(self, key: str, data: bytes) -> None:
        """Write ``data`` under ``key``, in place of what is there.

        Raises:
            botocore.exceptions.ClientError: with the store's answer, if it refuses the write.
        """
        self.counts.add("PutObject", sent=len(data))
        self._client.put_object(Bucket=self._bucket, Key=self._key(key), Body=data)

    def put_new(self, key: str, data: bytes) -> bool:
        """Write ``data`` under ``key`` if nothing is there, and say whether it was written.

        Raises:
            botocore.exceptions.ClientError: with the store's answer, if it refuses the write for another
                reason than a key that is there, or still meets other writes after `ATTEMPTS` sendings.
        """
        full, attempt = self._key(key), 1

        while True:
            self.counts.add("PutObject", sent=len(data))

            try:
                put_if_new(self._client, self._dialect, self._bucket, full, data)
                return True
            except ClientError as error:
                if code_of(error) in PRECONDITION_FAILED:
                    return False

                if code_of(error) not in CONFLICT or attempt == ATTEMPTS:
                    raise

                attempt += 1

    def get(self, key: str, start: int = 0, end: int | None = None) -> bytes:
        """Return the bytes ``start`` to ``end`` of ``key``, reading only those.

        Raises:
            ObjectNotFound: if nothing is kept under ``key``.
            ValueError: if the range is not within ``0 <= start <= end``.
        """
        full = self._key(key)

        if start < 0 or (end is not None and end < start):
            raise ValueError(f"bytes {start} to {end} are not a range")

        try:
            return read_range(self._client, self._bucket, full, start, end, self.counts)
        except ObjectNotFound:
            raise ObjectNotFound(key) from None

    def keys(self, prefix: str = "") -> list[str]:
        """Return, in increasing order, every key below the store's prefix that begins with ``prefix``."""
        found = listed(self._client, self._bucket, self._prefix + prefix, self.counts)

        return [full[len(self._prefix) :] for full in found]

    def _key(self, key: str) -> str:
        return self._prefix + object_key(key)


def _is_key(text: str) -> bool:
    try:
        object_key(text)
    except ValueError:
        return False

    return True
