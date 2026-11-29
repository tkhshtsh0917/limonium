"""The ledger: the last step, shown as it happened."""

from __future__ import annotations

from ledger_corpus import PAGE, SEARCH, URL
from ledger_setup import last_view, open_episode, take, view_of

from limonium.accounting import ByteEstimate
from limonium.contract import CanonicalValue, OpType, digest_of
from limonium.render import Ledger


def test_a_step_that_just_fits_its_share_is_shown_whole() -> None:
    renderer = Ledger()
    episode = open_episode(renderer)
    context = take(episode, SEARCH)
    share = ByteEstimate().count(f"\nLast step:\n{context.split(chr(10) + 'Last step:' + chr(10))[1]}")
    fitting = (share * 100 + 39) // 40

    assert renderer.render(last_view(episode), fitting).text.endswith(f"Document {URL}\n{PAGE}\n")
    assert "[...]" in renderer.render(last_view(episode), fitting - 3).text


def test_the_last_step_starts_with_what_the_policy_wrote_whatever_was_called_since() -> None:
    renderer = Ledger()
    episode = open_episode(renderer)
    context = take(episode, f"First thoughts.\n{SEARCH}")
    blobs = episode.kernel.blobs
    judged: dict[str, CanonicalValue] = {
        "role": "judge",
        "model": "nli@1",
        "params_hash": digest_of({}),
        "input_blob": blobs.put(b"Does the passage entail the claim?"),
        "output_blob": blobs.put(b"entails"),
        "tokens_in": 9,
        "tokens_cached": 0,
        "tokens_out": 1,
        "wall_ms": 20,
    }

    episode.kernel.record(OpType.MODEL_CALLED, "kernel", judged)

    assert (
        renderer.render(view_of(episode), 8_000).text.split("\nLast step:\n")[1] == context.split("\nLast step:\n")[1]
    )
