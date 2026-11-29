"""Digests: SHA-256 as 64 lowercase hexadecimal characters."""

from __future__ import annotations

import hashlib
import re

from .canonical import CanonicalValue, canonical_bytes

_DIGEST = re.compile(r"[0-9a-f]{64}")


def sha256_hex(data: bytes) -> str:
    """Return the SHA-256 digest of ``data`` as lowercase hexadecimal."""
    return hashlib.sha256(data).hexdigest()


def digest_of(value: CanonicalValue) -> str:
    """Return the digest of the canonical encoding of ``value``.

    Raises:
        CanonicalEncodingError: if ``value`` has no canonical form.
    """
    return sha256_hex(canonical_bytes(value))


def is_digest(text: str) -> bool:
    """Tell whether ``text`` has the form of a digest: 64 lowercase hexadecimal characters."""
    return _DIGEST.fullmatch(text) is not None
