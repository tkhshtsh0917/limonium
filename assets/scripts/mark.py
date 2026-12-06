"""The limonium mark, as SVG.

A spray of sea lavender: a stem that forks twice, and a cluster of small papery flowers at each tip.
The stem is the append-only log and its forks; filled flowers are claims whose quotes are anchored,
hollow ones claims still open. Flat colours only, so that it reads on light and dark backgrounds and
at small sizes. Imported by ``make_logo.py`` and ``make_social_preview.py``.
"""

from __future__ import annotations

COLOURS = ("#d6c8ff", "#b9a0ff", "#9877ec", "#7454cf")  # by depth in a cluster, pale at the top
WHITE = ("#ffffff",) * len(COLOURS)  # for a coloured ground, such as the header of the documentation
GREEN = "#4fae72"
SIZE = 256
RADIUS, STEP_X, STEP_Y = 15.0, 34.0, 30.0

# Each cluster: the centre of its top flower, its number of rows, and how much deeper its colours start.
CLUSTERS = ((128.0, 28.0, 3, 0), (60.0, 104.0, 2, 1), (196.0, 88.0, 2, 1))
HOLLOW = frozenset({(0, 1, 0), (1, 1, 1), (2, 0, 0)})  # (cluster, row, index) of the flowers drawn as outlines
STEMS = (
    "M128 246 V100",
    "M128 206 C112 198 80 184 66 152 L62 140",
    "M128 178 C144 170 176 158 190 132 L194 124",
)


def flower(x: float, y: float, colour: str, hollow: bool) -> str:
    """One flower: a filled circle, or the outline of one for a claim still open."""
    if hollow:
        return f'<circle cx="{x:g}" cy="{y:g}" r="{RADIUS - 3:g}" fill="none" stroke="{colour}" stroke-width="6"/>'

    return f'<circle cx="{x:g}" cy="{y:g}" r="{RADIUS:g}" fill="{colour}"/>'


def mark(x0: float = 0.0, y0: float = 0.0, scale: float = 1.0, colours: tuple[str, ...] = COLOURS) -> str:
    """The mark as an SVG group, in a ``SIZE`` x ``SIZE`` box placed at (x0, y0) and scaled.

    ``colours`` has one colour per depth in a cluster; white ones draw the stems in white too.
    """
    stem = "#ffffff" if colours == WHITE else GREEN
    parts = [
        f'<g transform="translate({x0:g} {y0:g}) scale({scale:g})">',
        f'<g fill="none" stroke="{stem}" stroke-width="10" stroke-linecap="round" stroke-linejoin="round">',
        *(f'<path d="{d}"/>' for d in STEMS),
        "</g>",
    ]

    for cluster, (top_x, top_y, rows, deeper) in enumerate(CLUSTERS):
        for row in range(rows):
            for index in range(row + 1):
                x = top_x + (index - row / 2) * STEP_X
                colour = colours[min(row + deeper, len(colours) - 1)]
                parts.append(flower(x, top_y + row * STEP_Y, colour, (cluster, row, index) in HOLLOW))

    parts.append("</g>")
    return "\n".join(parts)
