"""Runs on Kaggle, on a machine with two graphics cards. gpu/send.py fills in the two lines below."""

import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

COMMIT = "main"
TASKS = "[]"

OUT = Path("/kaggle/working/out")
PACKAGES = ["transformers==5.27.1", "peft==0.22.0", "accelerate==1.16.0", "bitsandbytes==0.51.0"]


def run(*command: str, **environment: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", *command],
        env={**os.environ, **environment},
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        check=False,
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    os.chdir(OUT.parent)
    # The machine has its own version of torch, which fits its graphics cards.
    for what in (PACKAGES, ["--no-deps", "--ignore-requires-python", f"git+https://github.com/Aisha-Aliyu/redress@{COMMIT}"]):
        done = run("pip", "install", "--quiet", *what)
        print(done.stdout[-3000:], flush=True)
        done.check_returncode()
    versions = {it["name"]: it["version"] for it in json.loads(run("pip", "list", "--format=json", "--quiet").stdout.split("\n")[0])}
    cards = subprocess.run(["nvidia-smi", "-L"], capture_output=True, text=True, check=False).stdout.splitlines()
    known = ("torch", "transformers", "peft", "accelerate", "bitsandbytes", "numpy")
    log = {"commit": COMMIT, "python": sys.version.split()[0], **{it: versions.get(it) for it in known}, "cards": len(cards), "tasks": []}
    print(json.dumps(log), flush=True)

    waiting: queue.SimpleQueue = queue.SimpleQueue()
    for task in json.loads(TASKS):
        waiting.put(task)

    def work(card: int) -> None:
        while True:
            try:
                task = waiting.get_nowait()
            except queue.Empty:
                return
            begin = time.time()
            done = run("redress.work", json.dumps(task), str(OUT), CUDA_VISIBLE_DEVICES=str(card), TOKENIZERS_PARALLELISM="false")
            print(f"--- card {card}: {task}\n{done.stdout[-6000:]}", flush=True)
            minutes = round((time.time() - begin) / 60, 1)
            log["tasks"].append({**task, "worked": done.returncode == 0, "minutes": minutes, "end": done.stdout[-2500:]})
            (OUT / "log.json").write_text(json.dumps(log, indent=1))

    workers = [threading.Thread(target=work, args=(card,)) for card in range(max(1, len(cards)))]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()


main()
