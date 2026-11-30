"""How a request reaches the server: a JSON body posted to a path, and a JSON object back."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Mapping
from typing import Any, Protocol


class ServerError(RuntimeError):
    """The server could not be reached, or did not answer a request with a JSON object."""


class Transport(Protocol):
    """Posts a request to the server and returns what it answers."""

    def post(self, path: str, body: Mapping[str, Any]) -> dict[str, Any]:
        """Post ``body`` as JSON to ``path`` and return the JSON object the server answers with.

        Raises:
            ServerError: if the request fails.
        """
        ...


class HttpTransport:
    """Posts over HTTP to a server at ``base_url``, as in ``http://127.0.0.1:8080``."""

    def __init__(self, base_url: str, timeout_s: float = 3600) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout_s = timeout_s

    def post(self, path: str, body: Mapping[str, Any]) -> dict[str, Any]:
        """Post ``body`` as JSON to ``path`` and return the JSON object the server answers with.

        Raises:
            ServerError: if the server cannot be reached, answers with an error status, or does
                not answer with a JSON object.
        """
        request = urllib.request.Request(
            self._base_url + path,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urllib.request.urlopen(request, timeout=self._timeout_s) as response:
                answer = json.loads(response.read())
        except urllib.error.HTTPError as error:
            raise ServerError(f"{path} answered {error.code}: {error.read()[:200]!r}") from error
        except (urllib.error.URLError, TimeoutError, ValueError) as error:
            raise ServerError(f"{path} could not be asked: {error}") from error

        if not isinstance(answer, dict):
            raise ServerError(f"{path} did not answer with a JSON object")

        return answer
