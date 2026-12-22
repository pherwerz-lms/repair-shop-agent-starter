"""The model that the loop talks to. Two kinds, with the same one method.

    model.reply(messages)  ->  {"stop_reason": "tool_use" or "end_turn" ...,
                                "content": [blocks],
                                "input_tokens": 812, "output_tokens": 40}

ReplayModel gives back replies that were written down before, so a practice
run is free, needs no key and is the same for everybody. LiveModel calls a
real model. The loop cannot tell the difference.
"""

import json
import math
from pathlib import Path

import settings

RECORDINGS = Path(__file__).parent.parent / "replay" / "recordings"

SUMMARY_REQUEST = (
    "Write a summary of the work so far, for yourself. It replaces everything above. "
    "Keep the goal, what is done, the decisions with their reasons, what is still open, "
    "and every id, day and name exactly as written. Do not call a tool."
)


def estimate(value):
    """A rough token count: one token for every four characters."""
    if not isinstance(value, str):
        value = json.dumps(value, ensure_ascii=False)
    return math.ceil(len(value) / 4)


def normal(text):
    return " ".join(text.split()).casefold()


class ReplayModel:
    """Plays back a recording. It looks the task up, and does not read the rest."""

    name = "replay"

    def __init__(self, system, tools, trial=1):
        self.system = system
        self.tools = tools
        self.trial = trial
        self.recording = None
        self.turn = 0

    def find(self, messages):
        task = normal(messages[0]["content"])
        for path in sorted(RECORDINGS.glob("*.json")):
            for recording in json.loads(path.read_text(encoding="utf-8")):
                if normal(recording["task"]) == task:
                    return recording
        note = "This is the replay model. It has no recording for this task. Use a task from the lessons, or run with --live."
        return {"trials": [[{"content": [{"type": "text", "text": note}]}]]}

    def reply(self, messages):
        if self.recording is None:
            self.recording = self.find(messages)
        trials = self.recording["trials"]
        replies = trials[(self.trial - 1) % len(trials)]
        chosen = replies[min(self.turn, len(replies) - 1)]
        if "if_error" in chosen and last_call_failed(messages):
            chosen = chosen["if_error"]
        self.turn += 1
        content = []
        for number, block in enumerate(chosen["content"], start=1):
            if block["type"] == "tool_use":
                block = {"type": "tool_use", "id": f"call_{self.turn}_{number}", "name": block["name"], "input": dict(block["input"])}
            content.append(block)
        asks = any(block["type"] == "tool_use" for block in content)
        return {
            "stop_reason": "tool_use" if asks else "end_turn",
            "content": content,
            "input_tokens": estimate(self.system) + estimate(self.tools) + estimate(messages),
            "output_tokens": estimate(content),
        }

    def summarise(self, messages):
        text = self.recording.get("summary", "No summary was recorded for this task.")
        return {"text": text, "input_tokens": estimate(self.system) + estimate(self.tools) + estimate(messages),
                "output_tokens": estimate(text)}


def last_call_failed(messages):
    content = messages[-1]["content"]
    return isinstance(content, list) and any(block.get("is_error") for block in content)


class LiveModel:
    """Calls a real model: Anthropic's API, or Ollama on this computer.

    Ollama answers the same kind of request, so one class serves both.
    """

    name = settings.MODEL

    def __init__(self, system, tools, max_tokens=4000):
        import anthropic

        if settings.VENDOR == "ollama":
            self.client = anthropic.Anthropic(base_url=settings.OLLAMA_URL, api_key="ollama")
        else:
            self.client = anthropic.Anthropic()
        self.system = system
        self.tools = tools
        self.max_tokens = max_tokens

    def reply(self, messages):
        response = self.client.messages.create(
            model=settings.MODEL, max_tokens=self.max_tokens,
            system=self.system, tools=self.tools, messages=messages,
        )
        return {
            "stop_reason": response.stop_reason,
            "content": [block.model_dump(exclude_none=True) for block in response.content],
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
        }

    def summarise(self, messages):
        last = messages[-1]
        content = last["content"]
        if isinstance(content, str):
            content = [{"type": "text", "text": content}]
        asking = messages[:-1] + [{"role": last["role"], "content": content + [{"type": "text", "text": SUMMARY_REQUEST}]}]
        reply = self.reply(asking)
        text = "\n".join(block["text"] for block in reply["content"] if block["type"] == "text")
        return {"text": text, "input_tokens": reply["input_tokens"], "output_tokens": reply["output_tokens"]}
