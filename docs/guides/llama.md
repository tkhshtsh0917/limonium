# Drive a model behind llama-server

The episode never calls a model; whoever drives it does. `limonium.llama` is one way to do that, with the standard library only, for a model behind a server compatible with llama.cpp's `llama-server`.

```python
from limonium.episode import carry_out
from limonium.llama import ChatTemplate, HttpTransport, ServerPolicy, Thinking

transport = HttpTransport("http://127.0.0.1:8080")
template = ChatTemplate.of(transport, Thinking.OFF)
policy = ServerPolicy(template, "qwen3.5-9b-q4_k_m@1", {"temperature": 0.0}, seed=1)

carry_out(episode, policy)
```

It takes care of what is easy to get wrong when a context is given to a chat model as the user's turn:

- the chat template is applied by the server (`ChatTemplate.of` asks the server how it wraps a context), so the text the model sees is exactly the one the server would build;
- where the template opens the model's turn itself, as with `<think>`, that opening is put back in front of what the model wrote, so the parser can tell thinking from the rest;
- the tokens read from the server's cache are the tokens it evaluated less those it computed anew;
- settings that are fractions are recorded in thousandths, because canonical JSON holds integers only.

| Option of `ServerPolicy` | What it does |
| --- | --- |
| `model` | the name the log records; it should tell the weights and their version apart |
| `sampling` | the settings of llama.cpp's `/completion`, such as `temperature` and `top_p` |
| `seed`, `max_output` | the seed of the server's sampler and the most tokens a step may write |
| `slot` | pins the requests to one slot of the server, so its cache serves one task |
| `stop` | strings at which the server ends the output |

To run several tasks at once, start the server with as many slots as tasks (`--parallel`), and give each task its own `slot`.
