"""A mistake in the plan would only show up after an hour on Kaggle. So these tests look for it first."""

import ast
import inspect
import json
import sys
from pathlib import Path

import pytest

from redress import work
from redress.train import Recipe

GPU = Path(__file__).parent.parent / "gpu"
PLAN = json.loads((GPU / "plan.json").read_text())


@pytest.mark.parametrize("task", PLAN["gpu"] + PLAN["cpu"], ids=lambda task: f"{task['do']} {task['name']}")
def test_every_task_can_start(task):
    options = {name: value for name, value in task.items() if name != "do"}
    known = inspect.signature(getattr(work, f"do_{task['do']}")).parameters
    if task["do"] == "train":
        Recipe(**{name: value for name, value in options.items() if name not in known})
        options = {name: value for name, value in options.items() if name in known}
    inspect.signature(getattr(work, f"do_{task['do']}")).bind(Path(), **options)


def test_only_models_that_were_kept_get_shrunk():
    kept = {task["name"] for task in PLAN["gpu"] if task.get("keep")}
    assert {task["name"] for task in PLAN["cpu"] if task["do"] == "pack"} <= kept


def test_the_names_are_different():
    names = [(task["do"], task["name"]) for task in PLAN["gpu"] + PLAN["cpu"]]
    assert len(names) == len(set(names))


def test_the_job_gets_the_commit_and_the_tasks(monkeypatch):
    monkeypatch.syspath_prepend(str(GPU))
    import send

    tasks = [{"do": "train", "name": 'it\'s "new"', "keep": True}]
    script = ast.parse(send.fill_in((GPU / "job.py").read_text(), "abc123", tasks))
    values = {node.targets[0].id: node.value for node in script.body if isinstance(node, ast.Assign)}
    assert ast.literal_eval(values["COMMIT"]) == "abc123"
    assert json.loads(ast.literal_eval(values["TASKS"])) == tasks
    sys.modules.pop("send")
