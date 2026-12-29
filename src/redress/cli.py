"""The commands of the training. GitHub Actions calls them one after the other."""

import argparse
import json
import random
import time
from dataclasses import asdict, astuple
from pathlib import Path

from redress.chats import Chat, Turn, load
from redress.exam import Answer, choices, examine, grade, moments, score
from redress.model import END, GREETING, before_step, encode
from redress.tools import Step

# Qwen's models think aloud unless their answer starts with an empty thought.
SILENT = "<think>\n\n</think>\n\n"


def write(out: Path, name: str, **result) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{name}.json").write_text(json.dumps(result, indent=1, default=asdict))
    print(json.dumps({name: value for name, value in result.items() if not isinstance(value, list)}, default=asdict)[:3000])


def open_model(place: str, revision: str | None = None):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    model = AutoModelForCausalLM.from_pretrained(place, revision=revision, dtype=torch.float32)
    return model.eval(), AutoTokenizer.from_pretrained(place, revision=revision)


def save_model(model, tokenizer, folder: Path) -> None:
    model.half().save_pretrained(folder)
    tokenizer.save_pretrained(folder)


def learn(options) -> None:
    """One round on one computer."""
    from redress.train import Recipe, lessons
    from redress.train import learn as go

    recipe = Recipe.read()
    model, tokenizer = open_model(str(options.model)) if options.round > 1 else open_model(recipe.base, recipe.revision)
    check_borders(tokenizer, load("dev")[:20])
    chats = lessons(recipe, options.round, options.part)[: options.limit]
    model, report = go(model, tokenizer, recipe, options.round, options.part, chats)
    if options.round == 1 and not Path(recipe.base).exists():
        from huggingface_hub import model_info

        report["base_version"] = model_info(recipe.base, revision=recipe.revision).sha
    save_model(model, tokenizer, options.out)
    write(options.out, "report", **report)


def average(options) -> None:
    """Puts the copies of all computers together."""
    from redress.train import average as mean
    from redress.train import loss_on

    folders = sorted(path.parent for path in options.parts.glob("*/model.safetensors"))
    if len(folders) != options.expect:
        raise SystemExit(f"There should be {options.expect} copies of the model, but there are {len(folders)}.")
    model, tokenizer = open_model(str(folders[0]))
    chats = load("dev")[:: options.every]
    alone = loss_on(model, tokenizer, chats)
    missing, unknown = model.load_state_dict(mean(folders), strict=False)
    if unknown or set(missing) - {"lm_head.weight"}:  # the last layer shares its weights with the first one
        raise SystemExit(f"The copies don't fit the model: {missing} {unknown}")
    together = loss_on(model, tokenizer, chats)
    save_model(model, tokenizer, options.out)
    reports = [json.loads((folder / "report.json").read_text()) for folder in folders]
    write(options.reports, f"round-{options.round}", round=options.round, one_copy=alone, average=together, parts=reports)


def shrink(options) -> None:
    """Makes small files for llama.cpp from a model."""
    from redress.packed import Packed
    from redress.packed import shrink as pack

    folder = options.model
    if not folder.exists():
        from huggingface_hub import snapshot_download

        folder = Path(snapshot_download(str(options.model), allow_patterns=["*.json", "*.txt", "model.safetensors"]))
    _, tokenizer = open_model(str(folder))
    files = pack(folder, options.out, options.kinds)
    with Packed(files["F16"]) as packed:
        if not packed.reads_like(lambda text: tokenizer.encode(text, add_special_tokens=False), load("dev")[:40]):
            raise SystemExit("llama.cpp cuts the text into other tokens.")
    write(options.out, "sizes", **{kind: round(file.stat().st_size / 1e6, 1) for kind, file in files.items()})


def exam(options) -> None:
    """The first two parts of the exam."""
    chats, begin = pupils(options), time.time()
    if options.who == "simple":
        from redress.simple import Simple

        answers = examine(Simple(load("train")), chats)
    else:
        # In small groups, so that both parts of the exam only have to read the long instructions once.
        with open_packed(options) as packed:
            answers = [it for k in range(0, len(chats), packed.together) for it in examine(packed, chats[k : k + packed.together])]
    minutes = round((time.time() - begin) / 60, 1)
    share = {"share": options.share, "shares": options.shares, "minutes": minutes}
    write(options.out, f"{options.name}-{options.share}", **about(options), **share, answers=[astuple(it) for it in answers])


def open_packed(options):
    from redress.packed import Packed
    from redress.prompt import instructions

    file = Path(options.who)
    if not file.exists():
        from huggingface_hub import hf_hub_download

        repo, _, name = options.who.rpartition("/")
        file = Path(hf_hub_download(repo, name))
    extra = {"system": instructions(load("train"))} if options.prompt else {}
    return Packed(file, lead=SILENT if options.silent else "", **extra)


def talk(options) -> None:
    """Lets the customers of the website talk to a model, and writes down what it does."""
    talks = {}
    with open_packed(options) as packed:
        for name, customer in json.loads(options.customers.read_text()).items():
            turns = [Turn("staff", [Step(text=GREETING)])]
            for line in customer["lines"]:
                turns.append(Turn("customer", [Step(text=line)]))
                turns.append(Turn("staff", packed.answer(customer["case"], turns)))
            talks[name] = [{"who": turn.who, "steps": [plain(step) for step in turn.steps]} for turn in turns]
    write(options.out, f"{options.name}-talks", **talks)


def plain(step: Step) -> dict:
    """A step as the website knows it."""
    return {"tool": step.tool, "details": list(step.details)} if step.tool else {"text": step.text}


def pick(options) -> None:
    """The third part of the exam."""
    from redress.prompt import instructions
    from redress.train import Reader

    model, tokenizer = open_model(options.who)
    asked = choices(moments(pupils(options)), options.number)
    reader = Reader(model, tokenizer, instructions(load("train")) if options.prompt else None)
    picked = reader.pick([(choice.question, choice.replies) for choice in asked])
    right = [(choice.question.chat, place == choice.right) for choice, place in zip(asked, picked, strict=True)]
    write(options.out, f"{options.name}-pick", **about(options), reply=score(right))


def report(options) -> None:
    """Puts the answers of all computers together and grades them."""
    unfinished = []
    for name in sorted({path.stem.rpartition("-")[0] for path in options.answers.glob("*-[0-9]*.json")}):
        shares = [json.loads(path.read_text()) for path in sorted(options.answers.glob(f"{name}-[0-9]*.json"))]
        # Without the answers of one computer, this would look like a whole exam with other grades.
        there = {share.pop("share") for share in shares}
        if any(there != set(range(share.pop("shares"))) for share in shares):
            unfinished.append(name)
            continue
        answers = [Answer(*row) for share in shares for row in share.pop("answers")]
        minutes = round(sum(share.pop("minutes") for share in shares), 1)
        chats = len({answer.chat for answer in answers})
        write(options.out, name, **shares[0], minutes=minutes, chats=chats, exam=grade(answers))
    if unfinished:
        raise SystemExit(f"Some computers didn't hand in their part of the exam for {', '.join(unfinished)}.")


def publish(options) -> None:
    """Puts the finished model on Hugging Face."""
    from huggingface_hub import HfApi

    api = HfApi()
    repo = f"{api.whoami()['name']}/{options.repo}"
    api.create_repo(repo, exist_ok=True)
    (options.model / "README.md").write_text(card(options.card.read_text(), options.results))
    for file in options.packed.glob("*.gguf"):
        file.rename(options.model / file.name)
    done = api.upload_folder(repo_id=repo, folder_path=options.model, commit_message=options.message)
    print(f"::notice title=Hugging Face::Published {repo} with commit {done.oid}")


def card(template: str, results: Path) -> str:
    """Fills the numbers into the text for Hugging Face."""

    def exam_of(name: str) -> dict:
        return json.loads((results / f"{name}.json").read_text())

    def cell(score: dict | None) -> str:
        return f"{score['right']:.0%} ({score['low']:.0%} to {score['high']:.0%})" if score else ""

    who = {name: exam_of(name) for name in ("before", "classifier", "big", "trained-q8_0")}
    rows = {
        "Right tool with the right details": [it["exam"]["exact"] for it in who.values()],
        "Right tool": [it["exam"]["tool"] for it in who.values()],
        "Knows whether to talk, wait or use a tool": [it["exam"]["timing"] for it in who.values()],
        "Finds the right reply among 20": [exam_of("before-pick")["reply"], None, None, exam_of("trained-pick")["reply"]],
    }
    table = "\n".join(f"| {name} | {' | '.join(map(cell, scores))} |" for name, scores in rows.items())
    text = template.replace("{table}", table)
    return text.replace("{chats}", f"{who['trained-q8_0']['chats']:,}").replace("{big_chats}", str(who["big"]["chats"]))


def about(options) -> dict:
    return {"who": options.who, "prompt": options.prompt, "part": options.part, "new_names": options.new_names}


def pupils(options) -> list[Chat]:
    """The chats of the exam: all of them, or a random sample. Several computers can share the work."""
    chats = load(options.part, renamed=1.0, seed=1) if options.new_names else load(options.part)
    if options.chats:
        # The first chats of a bigger sample are the same as those of a smaller one.
        random.Random(0).shuffle(chats)
        chats = chats[: options.chats]
    return chats[options.share :: options.shares]


def check_borders(tokenizer, chats: list[Chat]) -> None:
    """A model reads a chat in one piece when it learns, and step by step when it works. Both have to give the same tokens."""
    for chat in chats:
        whole, _ = encode(tokenizer, chat)
        for number, turn in enumerate(chat.turns):
            if turn.who != "staff":
                continue
            texts = [before_step(chat.turns[:number], turn.steps[:k]) for k in range(len(turn.steps) + 1)]
            # The turn ends right after its last word, not after a line break.
            texts[-1] = texts[-1].removesuffix("\n") + END
            for k, text in enumerate(texts):
                part = tokenizer.encode(text, add_special_tokens=False)
                if whole[: len(part)] != part:
                    raise ValueError(f"The tokens of chat {chat.id} change at step {k} of turn {number}.")


def main() -> None:
    parser = argparse.ArgumentParser(prog="redress", description=__doc__)
    commands = parser.add_subparsers(required=True)

    def add(do, **places):
        command = commands.add_parser(do.__name__, help=do.__doc__)
        command.set_defaults(do=do)
        for name, place in places.items():
            command.add_argument(f"--{name}", type=Path, default=Path(place))
        return command

    command = add(learn, model="model", out="copy")
    command.add_argument("round", type=int)
    command.add_argument("part", type=int)
    command.add_argument("--limit", type=int)
    command = add(average, parts="parts", out="model", reports="results")
    command.add_argument("round", type=int)
    command.add_argument("expect", type=int)
    command.add_argument("--every", type=int, default=7, help="use every 7th chat to measure the loss")
    command = add(shrink, model="model", out="packed")
    command.add_argument("--kinds", nargs="*", default=["Q8_0", "Q4_K_M"])
    add(report, answers="answers", out="results")
    command = add(publish, model="model", packed="packed", results="results", card="docs/model-card.md", out="results")
    command.add_argument("message")
    command.add_argument("--repo", default="redress")
    for do, out in ((exam, "answers"), (pick, "results"), (talk, "results")):
        command = add(do, out=out, customers="site/customers.json")
        command.add_argument("name")
        command.add_argument("who", help='a model, or "simple"')
        command.add_argument("--part", default="dev", choices=["dev", "test"])
        command.add_argument("--prompt", action="store_true", help="give it the long instructions")
        command.add_argument("--silent", action="store_true", help="keep it from thinking aloud")
        command.add_argument("--new-names", action="store_true", help="give all customers new names")
        command.add_argument("--chats", type=int, help="take a sample")
        command.add_argument("--share", type=int, default=0)
        command.add_argument("--shares", type=int, default=1)
        command.add_argument("--number", type=int, default=500)
    options = parser.parse_args()
    options.do(options)


if __name__ == "__main__":
    main()
