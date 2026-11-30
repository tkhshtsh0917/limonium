"""What a model returned in a recorded call, read back from the body of the call and the blobs."""

from __future__ import annotations

import json
from typing import cast

from ..ports import BlobStore, Completion


def recorded_completion(body: object, blobs: BlobStore) -> Completion:
    """Return what the model returned in a recorded call, read from the body of the call."""
    call = cast("dict[str, object]", body)
    settings = cast(str, call["params_hash"])

    return Completion(
        text=blobs.get(cast(str, call["output_blob"])).decode("utf-8"),
        model=cast(str, call["model"]),
        tokens_in=cast(int, call["tokens_in"]),
        tokens_cached=cast(int, call["tokens_cached"]),
        tokens_out=cast(int, call["tokens_out"]),
        wall_ms=cast(int, call["wall_ms"]),
        # Logs written before the settings were stored as blobs name settings that are not there.
        params=json.loads(blobs.get(settings)) if settings in blobs else {},
    )
