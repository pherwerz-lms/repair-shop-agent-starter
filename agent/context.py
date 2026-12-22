"""Keeping a long run inside the window: clear old results, then compact."""

from agent.model import estimate

CLEARED = "[Old result removed to save space. Call the tool again if you need it.]"


def clear_old_results(messages, keep=3):
    """A copy of the messages in which only the newest tool results are whole."""
    seen = 0
    copy = []
    for message in reversed(messages):
        content = message["content"]
        if isinstance(content, list):
            blocks = []
            for block in reversed(content):
                if block["type"] == "tool_result":
                    seen += 1
                    if seen > keep:
                        block = dict(block, content=CLEARED)
                blocks.append(block)
            message = dict(message, content=blocks[::-1])
        copy.append(message)
    return copy[::-1]


def compact(messages, task, summary):
    """A new, short history: the task in its own words, and the summary."""
    text = f"{task}\n\nYou have already worked on this. Your summary so far:\n{summary}\n\nCarry on from there."
    return [{"role": "user", "content": text}]


def too_long(messages, limit):
    return estimate(messages) > limit
