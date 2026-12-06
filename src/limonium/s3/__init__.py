"""Tasks in an S3-compatible object storage: an `ObjectStore` over a boto3 client. Needs ``limonium[s3]``.

    store = S3ObjectStore(boto3.client("s3", endpoint_url=...), "bucket", prefix="runs/")
    save_task_to(store, "acme", entries, blobs)

The store keeps the keys a local root keeps, below ``prefix``. Writing a key only if it is new is
the one step the storage must make atomic: S3 and the stores that follow it take ``If-None-Match:
*``, and Google Cloud Storage takes ``x-goog-if-generation-match: 0`` (`Dialect.GCS`). A store that
ignores the condition is refused when it is opened (`UnsupportedStore`).
"""

from .dialects import Dialect, UnsupportedStore
from .store import PROBE, S3ObjectStore

__all__ = ["PROBE", "Dialect", "S3ObjectStore", "UnsupportedStore"]
