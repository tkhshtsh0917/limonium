"""Objects in a local directory: each key is a path under the root, written whole by the durable writes.

The directory holds the same keys as an object storage would, so a task kept here can be copied to a
bucket as it is. Writing a new key links a file that is already on disk to its name, which fails when
the name exists: of writers that try the same key at once, exactly one succeeds.
"""

from __future__ import annotations

import os
from pathlib import Path

from ..ports import ObjectNotFound, object_key, object_range
from .durable import create_exclusively, write_atomically


class DirectoryObjectStore:
    """Objects under ``root``, one file for each key."""

    def __init__(self, root: Path | str) -> None:
        self._root = Path(root)

    def put(self, key: str, data: bytes) -> None:
        """Write ``data`` under ``key``, in place of what is there, once it has reached the disk."""
        write_atomically(self._path(key), data)

    def put_new(self, key: str, data: bytes) -> bool:
        """Write ``data`` under ``key`` if nothing is there, and say whether it was written."""
        try:
            create_exclusively(self._path(key), data)
        except FileExistsError:
            return False

        return True

    def get(self, key: str, start: int = 0, end: int | None = None) -> bytes:
        """Return the bytes ``start`` to ``end`` of ``key``, reading only those.

        Raises:
            ObjectNotFound: if no file is kept under ``key``.
            ValueError: if the range is not within ``0 <= start <= end``.
        """
        path = self._path(key)

        try:
            with path.open("rb") as file:
                # The size of the file that was opened, even if the key is written again meanwhile.
                first, last = object_range(os.fstat(file.fileno()).st_size, start, end)
                file.seek(first)
                return file.read(last - first)
        except (FileNotFoundError, IsADirectoryError, NotADirectoryError):
            raise ObjectNotFound(key) from None

    def keys(self, prefix: str = "") -> list[str]:
        """Return, in increasing order, every key under the root that begins with ``prefix``.

        Only the directory the prefix names up to its last ``/`` is walked. Files whose names begin
        with a dot are left out: they are writes not yet moved into place.
        """
        below = prefix.rpartition("/")[0]
        start = self._root.joinpath(*below.split("/")) if below else self._root
        found = []

        if not start.is_dir() or (below and any(part.startswith(".") for part in below.split("/"))):
            return []

        for path in start.rglob("*"):
            parts = path.relative_to(self._root).parts

            if path.is_file() and not any(part.startswith(".") for part in parts):
                found.append("/".join(parts))

        return sorted(key for key in found if key.startswith(prefix))

    def _path(self, key: str) -> Path:
        return self._root.joinpath(*object_key(key).split("/"))
