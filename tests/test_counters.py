"""Counting tokens with a tokenizer file, as the model it belongs to would."""

from __future__ import annotations

from pathlib import Path

import pytest
from tokenizers import Tokenizer, models, pre_tokenizers, processors

from limonium.accounting import ByteEstimate
from limonium.contract import sha256_hex
from limonium.counters import TokenizerCount
from limonium.ports import TokenCounter
from limonium.render import Ledger


@pytest.fixture
def words(tmp_path: Path) -> Path:
    """A tokenizer that takes every word and every mark for one token, and frames a text with two more."""
    vocabulary = {"[UNK]": 0, "[START]": 1, "[END]": 2, "the": 3, "company": 4}
    tokenizer = Tokenizer(models.WordLevel(vocabulary, unk_token="[UNK]"))
    tokenizer.pre_tokenizer = pre_tokenizers.Whitespace()
    tokenizer.post_processor = processors.TemplateProcessing(
        single="[START] $A [END]", special_tokens=[("[START]", 1), ("[END]", 2)]
    )
    path = tmp_path / "tokenizer.json"
    tokenizer.save(str(path))

    return path


def test_a_text_is_counted_in_the_tokens_of_the_tokenizer(words: Path) -> None:
    counter = TokenizerCount(words, "words")

    assert counter.count("the company") == 2
    assert counter.count("the company, founded in 1999.") == 7
    assert ByteEstimate().count("the company, founded in 1999.") == 8


def test_the_tokens_that_frame_a_text_are_not_counted(words: Path) -> None:
    assert TokenizerCount(words, "words").count("") == 0


def test_the_name_tells_the_label_and_the_file(words: Path) -> None:
    counter = TokenizerCount(words, "words")

    assert counter.name == f"words@{sha256_hex(words.read_bytes())[:12]}"
    assert TokenizerCount(str(words), "other").name == f"other@{sha256_hex(words.read_bytes())[:12]}"


def test_another_file_gives_another_name(words: Path, tmp_path: Path) -> None:
    changed = tmp_path / "changed.json"
    changed.write_bytes(words.read_bytes().replace(b'"company"', b'"firm"'))

    assert TokenizerCount(changed, "words").name != TokenizerCount(words, "words").name
    assert TokenizerCount(changed, "words").count("the firm") == 2


def test_a_renderer_takes_the_counter_into_its_name(words: Path) -> None:
    counter: TokenCounter = TokenizerCount(words, "words")

    assert Ledger(counter).name == f"ledger@1+greedy+break_even+rho10+{counter.name}"
