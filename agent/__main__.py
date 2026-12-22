"""Runs the lab agent on one task.

    uv run python -m agent "How many phones are booked for Thursday?"

    --yes            say yes to every change, without asking
    --server FILE    take the tools from this MCP server, and not from shop/tools.py
    --live           use a live model (see .env.example). This can cost money.
    --max-steps N    stop after N model calls
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).parent.parent
load_dotenv(ROOT / ".env")

import settings  # noqa: E402  (it reads the .env values)
from agent import jsonl  # noqa: E402
from agent.loop import run_agent  # noqa: E402
from agent.model import LiveModel, ReplayModel  # noqa: E402
from agent.policy import decide  # noqa: E402
from agent.prompt import system_prompt  # noqa: E402
from agent.toolbox import shop_tools  # noqa: E402
from shop import store  # noqa: E402


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def show(arguments):
    return ", ".join(f"{name}={json.dumps(value, ensure_ascii=False)}" for name, value in arguments.items())


def short(text, width=100):
    return text if len(text) <= width else text[: width - 3] + "..."


def ask_person(name, arguments):
    """Shows exactly what will happen, and waits for y, n or e."""
    print(f"\n  The agent wants to run {name}:")
    for key, value in arguments.items():
        print(f"    {key}: {value}")
    while True:
        try:
            answer = input("  Allow it? y = yes, n = no, e = edit: ").strip().lower()
        except EOFError:
            answer = "n"        # nobody is there to answer, so the answer is no
        if answer in ("y", "yes"):
            return "approve", arguments
        if answer in ("n", "no"):
            return "deny", arguments
        if answer in ("e", "edit"):
            edited = {}
            for key, value in arguments.items():
                new = input(f"    {key} [{value}]: ").strip()
                edited[key] = new or value
            return "edit", edited


def main():
    parser = argparse.ArgumentParser(prog="python -m agent")
    parser.add_argument("task")
    parser.add_argument("--yes", action="store_true")
    parser.add_argument("--server")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--max-steps", type=int, default=settings.MAX_STEPS)
    options = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if options.server:
        from agent.mcp_tools import connect, server_command

        with connect(server_command(options.server)) as tools:
            run(options, tools)
    else:
        run(options, shop_tools())


def run(options, tools):
    system = system_prompt(store.load()["today"])
    model = LiveModel(system, tools.definitions) if options.live else ReplayModel(system, tools.definitions)
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    trace = ROOT / "traces" / "runs" / f"{run_id}.jsonl"
    used = {"input": 0, "output": 0}

    def record(kind, **fields):
        jsonl.append(trace, {"run": run_id, "time": now(), "kind": kind, **fields})
        if kind in ("model", "compact"):
            used["input"] += fields["input_tokens"]
            used["output"] += fields["output_tokens"]
        if kind == "model":
            print(f"step {fields['step']}: the model stopped with {fields['stop_reason']}")
        if kind == "tool":
            print(f"  {name_and_arguments(fields)}")
            print(f"    -> {'ERROR: ' if fields['failed'] else ''}{short(fields['result'])}")

    def name_and_arguments(fields):
        return f"{fields['name']}({show(fields['arguments'])})"

    def audit(**fields):
        jsonl.append(ROOT / "audit.jsonl", {"time": now(), "run": run_id, **fields})

    jsonl.append(trace, {"run": run_id, "time": now(), "kind": "task", "task": options.task, "model": model.name})
    approve = (lambda name, arguments: ("approve", arguments)) if options.yes else ask_person
    result = run_agent(model, tools, options.task, max_steps=options.max_steps, token_budget=settings.TOKEN_BUDGET,
                       decide=decide, approve=approve, approver="--yes" if options.yes else "person",
                       record=record, audit=audit)
    price = settings.PRICES[model.name]
    cost = (used["input"] * price["input"] + used["output"] * price["output"]) / 1_000_000
    print(f"\nanswer: {result['answer'] or '(none)'}")
    print(f"stopped: {result['reason']} after {result['steps']} steps and {result['calls']} tool calls")
    print(f"tokens: {used['input']} in, {used['output']} out (${cost:.4f})")


if __name__ == "__main__":
    main()
