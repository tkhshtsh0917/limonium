"""Blobs in a directory, one file for each, named by the digest of its content."""

from __future__ import annotations

from pathlib import Path

from ..contract import blob_id, is_digest
from ..ports import BlobNotFound
from .durable import write_atomically


class DirectoryBlobStore:
    """Blobs under ``root/blobs``, in two levels of directories named by the first characters of the digest.

    Reading does not check that a file still holds what its name says: reading a task back does
    that once for every blob the task needs.
    """

    def __init__(self, root: Path | str) -> None:
        self._directory = Path(root) / "blobs"

    def put(self, data: bytes) -> str:
        """Store ``data`` and return its identifier. Content that is there already is not written again."""
        blob = blob_id(data)
        path = self.path(blob)

        if not path.is_file():
            write_atomically(path, data)

        return blob

    def get(self, blob: str) -> bytes:
        """Return the content of ``blob``.

        Raises:
            BlobNotFound: if no file holds it.
        """
        if not is_digest(blob):
            raise BlobNotFound(blob)

        try:
            return self.path(blob).read_bytes()
        except FileNotFoundError:
            raise BlobNotFound(blob) from None

    def __contains__(self, blob: str) -> bool:
        return is_digest(blob) and self.path(blob).is_file()

    def path(self, blob: str) -> Path:
        """Return the file that holds, or would hold, ``blob``."""
        return self._directory / blob[:2] / blob[2:4] / blob
