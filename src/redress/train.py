"""Fine-tuning on several ordinary computers at once.

Every computer gets its own part of the chats and trains a copy of the model on
them. After each round the copies are averaged, and all computers go on from the
average. The computers never have to talk to each other during a round, so slow
connections don't matter. The method is known as local SGD.
"""

import json
import math
import random
import re
import time
from dataclasses import dataclass
from pathlib import Path

import torch

from redress.chats import Chat, load
from redress.exam import Choice
from redress.model import before_step, encode


@dataclass(frozen=True)
class Recipe:
    base: str
    # The version of the base model on Hugging Face.
    revision: str = "main"
    rounds: int = 4
    parts: int = 10
    # The highest learning rate. It falls to almost nothing until the end of the last round.
    rate: float = 3e-4
    # Tokens in a batch, with the gaps.
    batch: int = 3000
    longest: int = 1024
    # Share of the chats whose customer gets a new name.
    renamed: float = 0.7
    # Rank of the LoRA matrices. With 0, all weights of the model get trained.
    rank: int = 0
    seed: int = 0

    @classmethod
    def read(cls, file: Path = Path("recipe.json")) -> "Recipe":
        return cls(**json.loads(file.read_text()))


def lessons(recipe: Recipe, turn: int, part: int) -> list[Chat]:
    """The chats for one computer. Each round deals them out anew, and gives the customers other names."""
    chats = load("train", recipe.renamed, seed=1000 * recipe.seed + turn)
    random.Random(1000 * recipe.seed + turn).shuffle(chats)
    return chats[part :: recipe.parts]


def rate_at(recipe: Recipe, turn: int, step: int, steps: int) -> float:
    """The learning rate. Each round starts with a few careful steps, because the optimizer remembers nothing."""
    progress = (turn - 1 + step / steps) / recipe.rounds
    warmup = min(1.0, (step + 1) / max(1, min(12, steps // 4)))
    return recipe.rate * warmup * (0.02 + 0.98 * (1 + math.cos(math.pi * progress)) / 2)


def batches(examples: list, size: int, chance: random.Random) -> list[list]:
    """Puts chats of about the same length together, so there are few gaps."""
    order = sorted(examples, key=lambda example: len(example[0]) + chance.random() * 40)
    groups, group = [], []
    for example in order:
        if group and (len(group) + 1) * len(example[0]) > size:
            groups.append(group)
            group = []
        group.append(example)
    groups.append(group)
    chance.shuffle(groups)
    return groups


def collate(group: list) -> tuple[torch.Tensor, torch.Tensor]:
    """One table for the tokens and one for what to learn. The gaps are at the end, where no other token looks at them."""
    longest = max(len(ids) for ids, _ in group)
    ids = torch.zeros(len(group), longest, dtype=torch.long)
    labels = torch.full((len(group), longest), -100)
    for row, (one, learned) in enumerate(group):
        ids[row, : len(one)] = torch.tensor(one)
        labels[row, : len(one)] = torch.tensor(learned)
    return ids, labels


def has_short_floats() -> bool:
    """Some processors can calculate with 16 bits, which is about twice as fast. On the others it would be slower."""
    try:
        return re.search(r"\b\w*bf16\b", Path("/proc/cpuinfo").read_text()) is not None
    except OSError:
        return False


def losses_of(model, group: list, short: bool = False) -> torch.Tensor:
    """How surprised the model is by each token that it should learn. The customer's words never get to the last layer."""
    core = model.get_base_model() if hasattr(model, "peft_config") else model
    ids, labels = collate(group)
    with torch.autocast("cpu", dtype=torch.bfloat16, enabled=short):
        thoughts = core.model(input_ids=ids, use_cache=False).last_hidden_state[:, :-1]
        learned = labels[:, 1:] != -100
        chances = core.lm_head(thoughts[learned])
    return torch.nn.functional.cross_entropy(chances.float(), labels[:, 1:][learned], reduction="none")


@torch.no_grad()
def loss_on(model, tokenizer, chats: list[Chat], size: int = 3000) -> float:
    model.eval()
    examples = [encode(tokenizer, chat) for chat in chats]
    return float(torch.cat([losses_of(model, group, has_short_floats()) for group in batches(examples, size, random.Random(0))]).mean())


def with_lora(model, rank: int):
    from peft import LoraConfig, get_peft_model

    return get_peft_model(model, LoraConfig(r=rank, lora_alpha=2 * rank, target_modules="all-linear", task_type="CAUSAL_LM"))


def learn(model, tokenizer, recipe: Recipe, turn: int, part: int, chats: list[Chat]) -> tuple[torch.nn.Module, dict]:
    """One round on one computer."""
    torch.manual_seed(1000 * recipe.seed + turn)
    if recipe.rank:
        model = with_lora(model, recipe.rank)
    model.train()
    examples = [(ids[: recipe.longest], labels[: recipe.longest]) for ids, labels in (encode(tokenizer, chat) for chat in chats)]
    groups = batches(examples, recipe.batch, random.Random(1000 * turn + part))
    weights = [weight for weight in model.parameters() if weight.requires_grad]
    optimizer = torch.optim.AdamW(weights, lr=recipe.rate, weight_decay=0.01, betas=(0.9, 0.98), fused=True)
    short, begin, losses = has_short_floats(), time.time(), []
    for step, group in enumerate(groups):
        for settings in optimizer.param_groups:
            settings["lr"] = rate_at(recipe, turn, step, len(groups))
        loss = losses_of(model, group, short).mean()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(weights, 1.0)
        optimizer.step()
        optimizer.zero_grad(set_to_none=True)
        losses.append(round(float(loss.detach()), 4))
        if step % 20 == 0:
            print(f"step {step + 1} of {len(groups)}: {losses[-1]:.3f}", flush=True)
    seconds = time.time() - begin
    tokens = sum(len(ids) for ids, _ in examples)
    report = {"round": turn, "part": part, "chats": len(chats), "tokens": tokens, "seconds": round(seconds), "short_floats": short}
    return (model.merge_and_unload() if recipe.rank else model).eval(), {**report, "losses": losses}


def average(folders: list[Path]) -> dict[str, torch.Tensor]:
    """The mean of every weight in several copies of a model."""
    from safetensors.torch import load_file

    total: dict[str, torch.Tensor] = {}
    for folder in folders:
        for name, weight in load_file(folder / "model.safetensors").items():
            share = weight.float() / len(folders)
            total[name] = total[name] + share if name in total else share
    return total


class Reader:
    """Takes the third part of the exam: which of twenty replies is the right one?"""

    def __init__(self, model, tokenizer, system=None):
        self.model, self.tokenizer, self.system = model, tokenizer, system

    def tokens(self, text: str) -> list[int]:
        return self.tokenizer.encode(text, add_special_tokens=False)

    @torch.no_grad()
    def pick(self, choices: list[Choice]) -> list[int]:
        """Takes the reply whose words are the most likely ones on average."""
        picked = []
        for choice in choices:
            moment = choice.moment
            system = {"system": self.system(moment.chat)} if self.system else {}
            start = torch.tensor([self.tokens(before_step(moment.turns, moment.done, **system))])
            replies = [self.tokens(reply) for reply in choice.replies]
            table, mask = collate([(reply, [1] * len(reply)) for reply in replies])
            mask = (mask == 1).long()
            # All replies have the same chat before them, so the model reads it once.
            with torch.autocast("cpu", dtype=torch.bfloat16, enabled=has_short_floats()):
                first = self.model(input_ids=start, use_cache=True, logits_to_keep=1)
                first.cache.batch_repeat_interleave(len(replies))
                rest = self.model(
                    input_ids=table[:, :-1],
                    attention_mask=torch.cat([torch.ones(len(replies), start.shape[1], dtype=torch.long), mask[:, :-1]], 1),
                    cache=first.cache,
                )
            logits = torch.cat([first.logits.expand(len(replies), -1, -1), rest.logits], 1).float()
            chances = logits.log_softmax(-1).gather(-1, table[..., None])[..., 0]
            picked.append(int(((chances * mask).sum(1) / mask.sum(1)).argmax()))
        return picked
