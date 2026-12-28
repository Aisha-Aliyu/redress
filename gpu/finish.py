"""Works through the part of the plan that needs no graphics card."""

import json
import subprocess
import sys
from pathlib import Path

plan = json.loads((Path(__file__).parent / "plan.json").read_text())
for task in plan["cpu"]:
    print(task, flush=True)
    subprocess.run([sys.executable, "-m", "redress.work", json.dumps(task), "downloaded/out"], check=True)
