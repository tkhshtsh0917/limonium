"""Counting tokens as a model does, with the model's own tokenizer.

This module needs the optional dependency `tokenizers`. The estimate that needs nothing,
`ByteEstimate`, is off by a different amount for prose than for markup; where contexts of different
make-up are compared, or a context has to fit a model's window, count with the model's tokenizer.
"""

from __future__ import annotations

from pathlib import Path

from tokenizers import Tokenizer

from .contract import sha256_hex


class TokenizerCount:
    """Counts the tokens a tokenizer file gives a text, without the tokens a chat template would add.

    The name carries the start of the file's digest: two counters of the same name count alike.
    """

    def __init__(self, path: str | Path, label: str) -> None:
        """Read the tokenizer at ``path``, a `tokenizer.json`, and name the counter after ``label``."""
        definition = Path(path).read_bytes()

        self._tokenizer = Tokenizer.from_str(definition.decode("utf-8"))
        self.name = f"{label}@{sha256_hex(definition)[:12]}"

    def count(self, text: str) -> int:
        """Return the number of tokens in ``text``."""
        return len(self._tokenizer.encode(text, add_special_tokens=False).ids)
