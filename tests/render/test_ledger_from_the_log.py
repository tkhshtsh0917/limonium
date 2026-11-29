"""The ledger: a context depends on nothing but the log."""

from __future__ import annotations

from helpers import rendered_again
from ledger_corpus import PARTS, PLACE, PRODUCT, SEARCH, YEAR
from ledger_setup import memos, open_episode, take

from limonium.accounting import Prices
from limonium.render import Ledger, Rewrite


def test_every_context_can_be_rendered_again_from_the_log() -> None:
    for rewrite in Rewrite:
        renderer = Ledger(rewrite=rewrite, prices=Prices(uncached=2))
        episode = open_episode(renderer)

        take(episode, f"{SEARCH}{PARTS}", YEAR, PLACE, PRODUCT, "<search>robots division</search>", *["Thinking."] * 6)
        take(episode, '<retract claim="c1">Wrong year.</retract>', "Thinking.")
        pairs = rendered_again(episode.kernel.entries(), episode.kernel.blobs, renderer)

        assert len(pairs) == 14
        assert all(recorded == again for recorded, again in pairs)


def test_a_fork_carries_the_settled_part_on_from_where_it_branched() -> None:
    episode = open_episode(Ledger(rewrite=Rewrite.NEVER))

    take(episode, f"{SEARCH}{PARTS}", YEAR, PLACE, PRODUCT)
    fork = episode.fork()
    take(episode, "Thinking.")
    take(fork, "Thinking.")

    assert memos(fork)[-1] == memos(episode)[-1]
    assert memos(fork)[-1]["paid"] > 0
