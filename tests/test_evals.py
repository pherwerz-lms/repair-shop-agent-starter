from evals.run import run_trial, scorecard
from evals.tasks import TASKS


def test_the_replay_scorecard():
    runs = [run_trial(task, trial) for task in TASKS for trial in (1, 2, 3)]
    passed = {task["name"]: sum(run["passed"] for run in runs if run["task"] == task["name"]) for task in TASKS}
    assert passed == {"count-thursday": 3, "move-and-tell": 2, "day-is-full": 3, "which-ngozi": 2, "new-booking": 3, "closed-sunday": 0}
    assert [run["broken"] for run in runs if run["broken"]] == [["changed-another-booking"]]
    assert scorecard(runs).endswith("13 of 18 runs passed (72%)")
