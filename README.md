# Repair shop agent: starter for AI engineering 4

A small agent for the bookings of Kemi's Phone Repairs, an invented shop. The loop is written by hand, in `agent/loop.py`. A person approves every change.

```text
uv sync
uv run pytest
uv run python -m agent "How many phones are booked for Thursday, and which day after it has room?"
uv run python -m shop.reset      # put the bookings back
uv run python -m evals.run       # six tasks, three runs each
```

| Folder | What is in it |
| --- | --- |
| `shop/` | The bookings and the four tools that work on them |
| `agent/` | The loop, the models, the permission policy, the MCP client, and helpers for long runs |
| `replay/` | The recordings that the replay model plays back |
| `servers/` | The finished MCP server of module 6 |
| `evals/` | Tasks with checks of the end state, and rules |
| `tests/` | Tests for all of it. They call no model. |

Nothing calls a real model unless you add `--live`. That needs a `.env` file: copy `.env.example`. A live run with Anthropic's API costs money. With Ollama it is free.

The recorded replies were written by hand for the course. They do not come from a real model. All names, numbers and bookings are invented.

## Licence

The code and the invented data in this repository are under the MIT licence: see `LICENSE`. You may copy, change and publish them, as long as the notice stays.
