import json

import pytest

from agent import context
from agent.loop import run_agent
from agent.model import ReplayModel
from agent.paths import OutsideFolder, inside
from agent.policy import decide


def ask(name, **arguments):
    return {"stop_reason": "tool_use", "content": [{"type": "tool_use", "id": "x", "name": name, "input": arguments}], "input_tokens": 100, "output_tokens": 10}


def say(text):
    return {"stop_reason": "end_turn", "content": [{"type": "text", "text": text}], "input_tokens": 100, "output_tokens": 10}


class Scripted:
    name = "scripted"

    def __init__(self, *replies):
        self.replies = list(replies)
        self.seen = []

    def reply(self, messages):
        self.seen.append(messages)
        return self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]

    def summarise(self, messages):
        return {"text": "SUMMARY", "input_tokens": 100, "output_tokens": 10}


class Tools:
    definitions = []

    def __init__(self):
        self.calls = []

    def call(self, name, arguments):
        self.calls.append((name, arguments))
        return "result " * 50, False


def test_finished():
    result = run_agent(Scripted(ask("find_bookings"), say("Done.")), Tools(), "task")
    assert result == {"reason": "finished", "answer": "Done.", "steps": 2, "tokens": 220, "calls": 1}


def test_step_limit_and_token_budget():
    model = Scripted(*[ask("find_bookings", limit=n) for n in range(30)])
    assert run_agent(model, Tools(), "task", max_steps=4)["reason"] == "step_limit"
    model = Scripted(*[ask("find_bookings", limit=n) for n in range(30)])
    result = run_agent(model, Tools(), "task", token_budget=300)
    assert (result["reason"], result["steps"]) == ("token_budget", 3)


def test_repeated_call():
    result = run_agent(Scripted(ask("find_bookings", day="x")), Tools(), "task")
    assert (result["reason"], result["calls"]) == ("repeated_call", 2)


@pytest.mark.parametrize("answer, ran", [("approve", True), ("deny", False), ("edit", True)])
def test_a_person_decides(answer, ran):
    tools, log = Tools(), []
    arguments = {"booking_id": "BK-0017", "day": "2027-01-15"}
    edited = dict(arguments, day="2027-01-16") if answer == "edit" else arguments
    run_agent(Scripted(ask("move_booking", **arguments), say("Done.")), tools, "task", decide=decide,
              approve=lambda name, given: (answer, edited), audit=lambda **fields: log.append(fields))
    assert tools.calls == ([("move_booking", edited)] if ran else [])
    assert log[0]["decision"] == ("allowed" if ran else "denied")
    assert log[0]["edited"] == (answer == "edit")


def test_nobody_to_ask_means_no():
    tools = Tools()
    run_agent(Scripted(ask("move_booking"), say("Done.")), tools, "task", decide=decide)
    assert tools.calls == []


def test_clearing_and_compaction():
    replies = [ask("find_bookings", limit=n) for n in range(6)] + [say("Done.")]
    model = Scripted(*replies)
    run_agent(model, Tools(), "task", keep_results=2)
    results = [b["content"] for m in model.seen[-1] if isinstance(m["content"], list) for b in m["content"] if b["type"] == "tool_result"]
    assert results.count(context.CLEARED) == 4
    model = Scripted(*replies)
    run_agent(model, Tools(), "task", compact_at=300)
    assert any(len(m) == 1 and "SUMMARY" in m[0]["content"] for m in model.seen)


def test_paths(tmp_path):
    assert inside(tmp_path, "notes/a.txt") == tmp_path.resolve() / "notes" / "a.txt"
    for name in ("../secret.txt", "notes/../../secret.txt", str(tmp_path.parent / "secret.txt")):
        with pytest.raises(OutsideFolder):
            inside(tmp_path, name)


def test_replay_is_the_same_every_time():
    task = [{"role": "user", "content": "Move Ngozi's repair to Saturday."}]
    first, second = ReplayModel("s", []).reply(task), ReplayModel("s", []).reply(task)
    assert json.dumps(first) == json.dumps(second)
