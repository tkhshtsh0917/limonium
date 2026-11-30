"""Posting to a server over HTTP: a JSON object comes back, and a failure is an error of the server."""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from limonium.llama import HttpTransport, ServerError


class _Echo(BaseHTTPRequestHandler):
    """Answers /echo with what it was sent, /list with a JSON list, and anything else with 404."""

    def do_POST(self) -> None:
        sent = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        answers = {"/echo": {"path": self.path, "sent": sent}, "/list": [1, 2]}

        if self.path not in answers:
            self.send_error(404)
            return

        data = json.dumps(answers[self.path]).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args: object) -> None:
        """Keep the test output quiet."""


@pytest.fixture
def base_url() -> Iterator[str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Echo)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    yield f"http://127.0.0.1:{server.server_address[1]}"

    server.shutdown()
    server.server_close()


def test_a_body_is_posted_as_json_and_the_answer_is_read_back(base_url: str) -> None:
    assert HttpTransport(base_url + "/").post("/echo", {"prompt": "名古屋"}) == {
        "path": "/echo",
        "sent": {"prompt": "名古屋"},
    }


@pytest.mark.parametrize(("path", "message"), [("/missing", "404"), ("/list", "JSON object")])
def test_an_error_status_or_an_answer_that_is_no_object_is_an_error_of_the_server(
    base_url: str, path: str, message: str
) -> None:
    with pytest.raises(ServerError, match=message):
        HttpTransport(base_url).post(path, {})


def test_a_server_that_cannot_be_reached_is_an_error_of_the_server() -> None:
    with pytest.raises(ServerError, match="could not be asked"):
        HttpTransport("http://127.0.0.1:9", timeout_s=2).post("/completion", {})
