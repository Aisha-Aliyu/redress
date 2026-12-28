"""Puts a finished model on Hugging Face, if the plan names one."""

import json
import sys
from pathlib import Path

from huggingface_hub import HfApi

plan = json.loads((Path(__file__).parent / "plan.json").read_text())
api = HfApi()
me = api.whoami()
role = me.get("auth", {}).get("accessToken", {}).get("role")
print(f"::notice title=Hugging Face::Signed in as {me['name']} with a key for: {role}")
if "publish" not in plan:
    sys.exit()
