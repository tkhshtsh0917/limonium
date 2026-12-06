"""Write the social preview of the repository (1280 x 640) as SVG: the mark, the name and a log that forks.

    python assets/scripts/make_social_preview.py assets/social-preview.svg
    rsvg-convert -w 1280 -h 640 assets/social-preview.svg -o assets/social-preview.png

The text is set in Inter, which has to be installed where the PNG is rendered. The entries of the log
come from a seeded random generator, so the same command gives the same image. An existing file is not
overwritten unless ``--force`` is given.
"""

from __future__ import annotations

import argparse
import random
from pathlib import Path

from mark import COLOURS, GREEN, mark

WIDTH, HEIGHT = 1280, 640
BACKGROUND = "#140f2b"
TEXT_X = 596
SEED = 20261206


def log(rng: random.Random, y: int, width: int) -> list[str]:
    """An append-only log of 24 entries, and a fork that leaves it at the 15th and goes on above it."""
    count, fork_at, gap = 24, 14, width / 24
    fork_y = y - 46
    fork_x = TEXT_X + fork_at * gap
    parts = [
        f'<path d="M{TEXT_X} {y} H{TEXT_X + (count - 1) * gap:.1f}" stroke="#ffffff" stroke-opacity="0.18" '
        'stroke-width="3" stroke-linecap="round"/>',
        f'<path d="M{fork_x:.1f} {y} C{fork_x + gap:.1f} {y} {fork_x + gap:.1f} {fork_y} {fork_x + 2 * gap:.1f} {fork_y} '
        f'H{TEXT_X + (count - 1) * gap:.1f}" fill="none" stroke="{GREEN}" stroke-width="3" stroke-linecap="round"/>',
    ]
    entries = [(TEXT_X + i * gap, y) for i in range(count)]
    entries += [(TEXT_X + i * gap, fork_y) for i in range(fork_at + 2, count)]

    for x, entry_y in entries:
        if rng.random() < 0.3:
            colour = COLOURS[rng.randrange(1, len(COLOURS))]
            parts.append(f'<circle cx="{x:.1f}" cy="{entry_y}" r="7" fill="{colour}"/>')
        else:
            parts.append(f'<circle cx="{x:.1f}" cy="{entry_y}" r="4" fill="#ffffff" opacity="0.35"/>')

    return parts


def chips(y: int, labels: tuple[str, ...]) -> list[str]:
    """Outlined labels in a row."""
    parts, x = [], TEXT_X
    for label in labels:
        width = int(len(label) * 12.4 + 36)
        parts.append(
            f'<rect x="{x}" y="{y}" width="{width}" height="40" rx="20" fill="none" stroke="#9877ec" stroke-width="1.5"/>'
        )
        parts.append(
            f'<text x="{x + width / 2:g}" y="{y + 27}" text-anchor="middle" font-family="Inter" font-weight="500" '
            f'font-size="21" fill="#ebe4ff">{label}</text>'
        )
        x += width + 14
    return parts


def svg() -> str:
    """The whole SVG document of the preview."""
    text = 'font-family="Inter" font-size="31" fill="#d3c9f5"'
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}">',
        f'<rect width="{WIDTH}" height="{HEIGHT}" fill="{BACKGROUND}"/>',
        mark(x0=72, y0=80, scale=1.875),
        f'<text x="{TEXT_X - 4}" y="246" font-family="Inter Display" font-weight="700" font-size="136" '
        'letter-spacing="-3" fill="#ffffff">limonium</text>',
        f'<text x="{TEXT_X}" y="304" {text}>Deterministic memory harness</text>',
        f'<text x="{TEXT_X}" y="344" {text}>for information-seeking agents</text>',
        *log(random.Random(SEED), 448, 580),
        *chips(484, ("lossless evidence", "append-only log", "replay")),
        f'<text x="{TEXT_X}" y="580" font-family="Inter" font-size="21" fill="#9a8fcf">github.com/tkhshtsh0917/limonium</text>',
        "</svg>",
    ]
    return "\n".join(parts) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("out", type=Path, help="the SVG file to write")
    parser.add_argument("--force", action="store_true", help="overwrite the file if it exists")
    args = parser.parse_args()

    if args.out.exists() and not args.force:
        parser.error(f"{args.out} exists; pass --force to overwrite it")
    args.out.write_text(svg(), encoding="utf-8")


if __name__ == "__main__":
    main()
