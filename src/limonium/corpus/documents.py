"""A document of a fixed corpus."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True, slots=True)
class Document:
    """A document by its URL. `site` is the unit in which sources count as independent; it defaults to the host.

    Raises:
        ValueError: if no site is given and the URL names no host.
    """

    url: str
    text: str
    site: str = ""

    def __post_init__(self) -> None:
        if not self.site:
            host = urlsplit(self.url).hostname

            if not host:
                raise ValueError(f"no site is given for {self.url!r}, and it names no host")

            object.__setattr__(self, "site", host)
