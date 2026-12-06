"""Blobs in a store of objects, one object for each, under a key named by the digest of its content."""

from __future__ import annotations

from pathlib import Path

from ..contract import blob_id, is_digest
from ..ports import BlobNotFound, ObjectNotFound, ObjectStore
from .objects import DirectoryObjectStore


def blob_key(blob: str) -> str:
    """Return the key of ``blob``: two levels named by the first characters of its digest, then the digest."""
    return f"blobs/{blob[:2]}/{blob[2:4]}/{blob}"


class ObjectBlobStore:
    """Blobs under ``blobs/`` in a store of objects, shared by every task the store keeps.

    Reading does not check that an object still holds what its key says: reading a task back does
    that once for every blob the task needs.
    """

    def __init__(self, objects: ObjectStore) -> None:
        self._objects = objects

    def put(self, data: bytes) -> str:
        """Store ``data`` and return its identifier. Content that is there already is not written again."""
        blob = blob_id(data)

        if blob not in self:
            self._objects.put(blob_key(blob), data)

        return blob

    def get(self, blob: str) -> bytes:
        """Return the content of ``blob``.

        Raises:
            BlobNotFound: if the store does not hold it.
        """
        if not is_digest(blob):
            raise BlobNotFound(blob)

        try:
            return self._objects.get(blob_key(blob))
        except ObjectNotFound:
            raise BlobNotFound(blob) from None

    def __contains__(self, blob: str) -> bool:
        if not is_digest(blob):
            return False

        try:
            self._objects.get(blob_key(blob), 0, 0)
        except ObjectNotFound:
            return False

        return True


class DirectoryBlobStore(ObjectBlobStore):
    """Blobs under ``root/blobs``, one file for each, as `DirectoryObjectStore` keeps them."""

    def __init__(self, root: Path | str) -> None:
        self._root = Path(root)
        super().__init__(DirectoryObjectStore(self._root))

    def path(self, blob: str) -> Path:
        """Return the file that holds, or would hold, ``blob``."""
        return self._root.joinpath(*blob_key(blob).split("/"))
