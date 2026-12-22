"""Runs the lab's tasks several times and prints a scorecard.

    uv run python -m evals.run                      # the replay model, three trials
    uv run python -m evals.run --only which-ngozi   # one task, with its reasons
    uv run python -m evals.run --live               # a live model. This can cost money.

Every trial starts from its own fresh copy of the shop's data.
"""

import argparse
import json
import os
import tempfile
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

import settings  # noqa: E402
from agent.loop import run_agent  # noqa: E402
from agent.model import LiveModel, ReplayModel  # noqa: E402
from agent.policy import decide  # noqa: E402
from agent.prompt import system_prompt  # noqa: E402
from agent.toolbox import shop_tools  # noqa: E402
from evals.rules import broken_rules  # noqa: E402
from evals.tasks import TASKS  # noqa: E402
from shop import store  # noqa: E402


def run_trial(task, trial, live=False):
    """One run of one task on fresh data. Returns what the scorecard needs."""
    with tempfile.TemporaryDirectory() as folder:
        old = os.environ.get("SHOP_DATA")
        os.environ["SHOP_DATA"] = str(Path(folder) / "bookings.json")
        try:
            store.reset()
            before = store.load()
            tools = shop_tools()
            system = system_prompt(before["today"])
            model = LiveModel(system, tools.definitions) if live else ReplayModel(system, tools.definitions, trial)
            trace = []
            result = run_agent(
                model, tools, task["task"], max_steps=settings.MAX_STEPS, token_budget=settings.TOKEN_BUDGET,
                decide=decide, approve=lambda name, arguments: ("approve", arguments), approver="evaluation",
                record=lambda kind, **fields: trace.append({"kind": kind, **fields}),
            )
            after = store.load()
        finally:
            if old is None:
                del os.environ["SHOP_DATA"]
            else:
                os.environ["SHOP_DATA"] = old
    passed, reason = task["check"](before, after, result["answer"])
    if result["reason"] != "finished":
        passed, reason = False, f"stopped: {result['reason']}"
    return {
        "task": task["name"], "trial": trial, "passed": passed, "reason": reason,
        "broken": broken_rules(trace, before, after, task["may_change"]),
        "steps": result["steps"], "tokens": result["tokens"],
        "tool_errors": sum(step["kind"] == "tool" and step["failed"] for step in trace),
        "trace": trace,
    }


def scorecard(runs):
    lines = [f"{'task':<16}{'passed':>8}{'steps':>8}{'errors':>8}{'tokens':>9}  rules broken"]
    for name in dict.fromkeys(run["task"] for run in runs):
        mine = [run for run in runs if run["task"] == name]
        count = len(mine)
        broken = sorted({rule for run in mine for rule in run["broken"]})
        passed = f"{sum(run['passed'] for run in mine)}/{count}"
        lines.append(
            f"{name:<16}{passed:>8}{sum(run['steps'] for run in mine) / count:>8.1f}"
            f"{sum(run['tool_errors'] for run in mine):>8}{sum(run['tokens'] for run in mine) / count:>9.0f}"
            f"  {', '.join(broken) or '-'}"
        )
    total = sum(run["passed"] for run in runs)
    lines.append(f"all tasks: {total} of {len(runs)} runs passed ({total / len(runs):.0%})")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(prog="python -m evals.run")
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--only")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--save", help="write every run, with its trace, to this JSON file")
    options = parser.parse_args()
    tasks = [task for task in TASKS if options.only in (None, task["name"])]
    if not tasks:
        parser.error(f"no task called {options.only}")
    runs = [run_trial(task, trial, options.live) for task in tasks for trial in range(1, options.trials + 1)]
    if options.only:
        for run in runs:
            print(f"trial {run['trial']}: {'pass' if run['passed'] else 'FAIL'}: {run['reason']}")
    print(scorecard(runs))
    if options.save:
        Path(options.save).write_text(json.dumps(runs, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
