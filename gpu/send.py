"""Sends the training to Kaggle, waits for it and brings the results back. GitHub Actions runs this."""

import json
import os
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).parent
SLUG = "redress-training"


def fill_in(script: str, commit: str, tasks: list[dict]) -> str:
    for old, new in (('COMMIT = "main"', f"COMMIT = {commit!r}"), ('TASKS = "[]"', f"TASKS = {json.dumps(tasks)!r}")):
        if script.count(old) != 1:
            raise ValueError(f"gpu/job.py needs exactly one line {old}")
        script = script.replace(old, new)
    return script


def about(user: str) -> dict:
    return {
        "id": f"{user}/{SLUG}",
        "title": "Redress training",
        "code_file": "job.py",
        "language": "python",
        "kernel_type": "script",
        "is_private": True,
        "enable_gpu": True,
        "enable_internet": True,
        "machine_shape": "NvidiaTeslaT4",
    }


def fail(message: str) -> None:
    """Shows the reason on the page of the pull request, too."""
    print(f"::error title=Training::{message.strip()}".replace("\n", "%0A"))
    sys.exit(1)


def main(commit: str, out: Path) -> None:
    tasks = json.loads((HERE / "plan.json").read_text())["gpu"]
    # It asks for a key as soon as somebody imports it.
    from kaggle.api.kaggle_api_extended import KaggleApi

    api = KaggleApi()
    api.authenticate()
    user = api.get_config_value("username")
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / "job.py").write_text(fill_in((HERE / "job.py").read_text(), commit, tasks))
        (Path(folder) / "kernel-metadata.json").write_text(json.dumps(about(user)))
        answer = api.kernels_push(folder)
    if answer.error:
        fail(f"Kaggle said no: {answer.error}")
    kernel = f"{user}/{SLUG}/{answer.version_number}"
    print(f"Sent version {answer.version_number}", flush=True)

    state = ""
    while state not in {"complete", "error", "cancel_acknowledged"}:
        time.sleep(30)
        answer = api.kernels_status(kernel)
        now = str(answer.status).split(".")[-1].lower()
        if now != state:
            print(time.strftime("%H:%M"), now, flush=True)
            state = now
    out.mkdir(parents=True, exist_ok=True)
    api.kernels_output(kernel, str(out), quiet=False)
    if state != "complete":
        fail(f"Kaggle stopped the training: {answer.failure_message or state}")


if __name__ == "__main__":
    try:
        main(os.environ["GITHUB_SHA"], Path("downloaded"))
    except Exception as error:  # so that the reason is easy to find
        fail(f"{type(error).__name__}: {str(error)[:600]}")
