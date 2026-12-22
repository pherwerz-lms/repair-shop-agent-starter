"""Every setting that changes when models change, in one place.

Anthropic's prices were checked for AI engineering 2 on 22 December 2026, in US
dollars per million tokens. A local model costs nothing.
"""

import os

VENDOR = os.environ.get("AGENT_VENDOR", "anthropic")

MODELS = {
    "anthropic": "claude-haiku-5-5",
    "ollama": "qwen3:4b",
}
MODEL = MODELS[VENDOR]

PRICES = {
    "claude-haiku-5-5": {"input": 0.10, "output": 0.50},
    "qwen3:4b": {"input": 0.0, "output": 0.0},
    "replay": {"input": 0.0, "output": 0.0},
}

OLLAMA_URL = "http://localhost:11434"

# The limits of one run.
MAX_STEPS = 12
TOKEN_BUDGET = 60_000
