"""A policy that continues contexts with a model behind a server compatible with llama.cpp's `llama-server`.

The episode never calls a model; whoever drives it does. This package is one way to do that, with
the standard library only. It takes care of what is easy to get wrong when a context is given to a
chat model as the user's turn:

- the chat template is applied by the server, so that the text the model sees is exactly the one
  the server would build;
- where the template opens the model's turn itself, as with ``<think>``, that opening is put back in
  front of what the model wrote, so that the parser can tell thinking from the rest;
- the tokens read from the server's cache are the tokens it evaluated less those it computed anew;
- settings that are fractions are recorded in thousandths, because canonical JSON holds integers only.
"""

from .policy import ServerPolicy
from .template import CHATML_TURN, ChatTemplate, Thinking
from .transport import HttpTransport, ServerError, Transport

__all__ = ["CHATML_TURN", "ChatTemplate", "HttpTransport", "ServerError", "ServerPolicy", "Thinking", "Transport"]
