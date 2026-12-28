"""One task of the plan in gpu/plan.json. Every task writes one file with its results."""

import json
import shutil
import sys
import time
from dataclasses import asdict
from pathlib import Path

import torch

from redress.chats import load
from redress.exam import Report, examine
from redress.model import before_step, encode
from redress.pack import Packed, pack
from redress.simple import Simple
from redress.students import Student, instructions
from redress.train import Recipe, load_base, revision_of, train

# Qwen's models think aloud unless their answer starts with an empty thought.
SILENT = "<think>\n\n</think>\n\n"


def do_train(out: Path, name: str, part: str = "dev", number: int | None = None, keep: bool = False, limit: int | None = None, **recipe):
    """Trains a model and gives it the exam. `limit` is for a quick try with a few chats."""
    recipe = Recipe(**recipe)
    model, tokenizer = load_base(recipe.base)
    chats, dev = load("train", recipe.renamed, recipe.seed)[:limit], load("dev")[:limit]
    check_borders(tokenizer, dev[:20])
    result = {"base": recipe.base, "revision": revision_of(recipe.base), "weights": model.num_parameters()}
    model, result["history"] = train(model, tokenizer, recipe, chats, dev, out / f"{name}-progress.json")
    if keep:
        folder = out / "models" / name
        model.half().save_pretrained(folder)
        tokenizer.save_pretrained(folder)
    student = Student(model, tokenizer)
    result["exam"] = examine(student, load(part), number)
    # The same chats, but with customers whose names it has never seen.
    result["new_names"] = examine(student, load(part, renamed=1.0, seed=1), number)
    return result


def do_prompt(out: Path, name: str, base: str, part: str = "dev", number: int | None = None, bits: int = 16, silent: bool = False):
    """Gives the best instructions to a model that got no training."""
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    small = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.float16)
    model = AutoModelForCausalLM.from_pretrained(
        base, dtype=torch.float16, device_map={"": 0}, quantization_config=small if bits == 4 else None
    ).eval()
    tokenizer = AutoTokenizer.from_pretrained(base)
    student = Student(model, tokenizer, instructions(load("train")), SILENT if silent else "", 16_000)
    result = {"base": base, "revision": revision_of(base), "weights": model.num_parameters(), "bits": bits}
    return {**result, "exam": examine(student, load(part), number)}


def do_simple(out: Path, name: str, part: str = "dev", number: int | None = None):
    """The classifier with its rules, without a language model."""
    simple = Simple(load("train"))
    return {"weights": int(sum(it.coef_.size for it in (simple.when, simple.which))), "exam": examine(simple, load(part), number)}


def do_pack(out: Path, name: str, kinds: list[str], part: str = "dev", number: int | None = None):
    """Shrinks a model that a training task has kept, and gives each small version the exam."""
    from transformers import AutoTokenizer

    model, tools, result = out / "models" / name, Path("tools"), {}
    tokenizer = AutoTokenizer.from_pretrained(model)
    for kind, file in pack(model, kinds, out, tools).items():
        begin, packed = time.time(), Packed(file, tools)
        packed.check_tokens(tokenizer, load("dev")[:20])
        report = examine(packed, load(part), number)
        packed.close()
        result[kind] = {"megabytes": round(file.stat().st_size / 1e6, 1), "minutes": minutes_since(begin), "exam": report}
        shutil.move(file, model / file.name)
    return {"packed": result}


def check_borders(tokenizer, chats: list) -> None:
    """A model reads a chat in one piece when it learns, and step by step when it works. Both have to give the same tokens."""
    for chat in chats:
        whole, _ = encode(tokenizer, chat)
        for number, turn in enumerate(chat.turns):
            for k in range(len(turn.steps) if turn.who == "staff" else 0):
                part = tokenizer.encode(before_step(chat.turns[:number], turn.steps[:k]), add_special_tokens=False)
                if whole[: len(part)] != part:
                    raise ValueError(f"The tokens of chat {chat.id} change at step {k} of turn {number}.")


def minutes_since(begin: float) -> float:
    return round((time.time() - begin) / 60, 1)


def main() -> None:
    task, out = json.loads(sys.argv[1]), Path(sys.argv[2])
    do, name, begin = task.pop("do"), task["name"], time.time()
    result = {"train": do_train, "prompt": do_prompt, "simple": do_simple, "pack": do_pack}[do](out, **task)
    machine = torch.cuda.get_device_name() if torch.cuda.is_available() else "no graphics card"
    result = {"name": name, "do": do, "task": task, **result, "minutes": minutes_since(begin), "machine": machine}
    plain = json.dumps(result, indent=1, default=lambda it: asdict(it) if isinstance(it, Report) else str(it))
    (out / f"{name}-{do}.json").write_text(plain)


if __name__ == "__main__":
    main()
