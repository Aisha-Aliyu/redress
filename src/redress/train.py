"""Fine-tuning: a small model reads the training chats and learns to write the staff's side."""

import json
import math
import random
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import torch

from redress.chats import Chat
from redress.model import encode


@dataclass
class Recipe:
    base: str
    # Rank of the LoRA matrices. With 0, all weights of the model get trained.
    rank: int = 32
    epochs: float = 3
    rate: float = 4e-4
    # Tokens in a batch, with the padding.
    batch: int = 12_000
    longest: int = 1024
    # Share of the chats whose customer gets a new name.
    renamed: float = 0.7
    seed: int = 0


def revision_of(name: str) -> str:
    """The version of a model on Hugging Face. The folder of the download has it as its name."""
    from huggingface_hub import try_to_load_from_cache

    found = None if Path(name).exists() else try_to_load_from_cache(name, "config.json")
    return Path(found).parent.name if isinstance(found, str) else "local"


def load_base(name: str, dtype=None):
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(name)
    model = AutoModelForCausalLM.from_pretrained(name, dtype=dtype or torch.float32)
    return model.to("cuda" if torch.cuda.is_available() else "cpu"), tokenizer


def with_lora(model, rank: int):
    from peft import LoraConfig, get_peft_model

    config = LoraConfig(r=rank, lora_alpha=2 * rank, lora_dropout=0.05, target_modules="all-linear", task_type="CAUSAL_LM")
    return get_peft_model(model, config)


def batches(examples: list, size: int, chance: random.Random) -> list[list]:
    """Puts chats of about the same length together, so there is little padding."""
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


def collate(group: list, device) -> dict[str, torch.Tensor]:
    longest = max(len(ids) for ids, _ in group)
    ids = torch.zeros(len(group), longest, dtype=torch.long)
    labels = torch.full((len(group), longest), -100)
    mask = torch.zeros(len(group), longest, dtype=torch.long)
    for row, (one, learned) in enumerate(group):
        ids[row, : len(one)] = torch.tensor(one)
        labels[row, : len(one)] = torch.tensor(learned)
        mask[row, : len(one)] = 1
    return {"input_ids": ids.to(device), "labels": labels.to(device), "attention_mask": mask.to(device)}


def losses_of(model, batch: dict[str, torch.Tensor]) -> torch.Tensor:
    """How surprised the model is by each token that it should learn.

    The last layer turns every token into 150,000 chances. That fills the memory
    of the graphics card, so the customer's words never get there.
    """
    core = model.get_base_model() if hasattr(model, "peft_config") else model
    with torch.autocast(model.device.type, dtype=torch.float16, enabled=model.device.type == "cuda"):
        thoughts = core.model(input_ids=batch["input_ids"], attention_mask=batch["attention_mask"]).last_hidden_state
        labels = batch["labels"][:, 1:]
        learned = labels != -100
        chances = core.lm_head(thoughts[:, :-1][learned])
    return torch.nn.functional.cross_entropy(chances.float(), labels[learned], reduction="none")


@torch.no_grad()
def loss_on(model, examples: list, size: int) -> float:
    model.eval()
    losses = [losses_of(model, collate(group, model.device)) for group in batches(examples, size, random.Random(0))]
    model.train()
    return float(torch.cat(losses).mean())


def train(model, tokenizer, recipe: Recipe, chats: list[Chat], dev: list[Chat], log: Path | None = None):
    """Trains the model and returns what happened on the way."""
    torch.manual_seed(recipe.seed)
    chance = random.Random(recipe.seed)
    model.config.use_cache = False
    if recipe.rank:
        model = with_lora(model, recipe.rank)
    model.train()

    def ready(some: list[Chat]) -> list:
        return [(ids[: recipe.longest], labels[: recipe.longest]) for ids, labels in (encode(tokenizer, it) for it in some)]

    lessons, checks = ready(chats), ready(dev)
    rounds = math.ceil(recipe.epochs)
    plan = [group for _ in range(rounds) for group in batches(lessons, recipe.batch, chance)]
    steps = max(1, round(len(plan) * recipe.epochs / rounds))
    warmup = max(1, steps // 25)
    weights = [weight for weight in model.parameters() if weight.requires_grad]
    optimizer = torch.optim.AdamW(weights, lr=recipe.rate, weight_decay=0.01, betas=(0.9, 0.98))
    pace = torch.optim.lr_scheduler.LambdaLR(
        optimizer, lambda k: min((k + 1) / warmup, 0.02 + 0.98 * (1 + math.cos(math.pi * k / steps)) / 2)
    )
    is_gpu = model.device.type == "cuda"
    scaler = torch.amp.GradScaler("cuda", enabled=is_gpu)
    history = {"recipe": asdict(recipe), "trained": sum(w.numel() for w in weights), "steps": steps, "losses": [], "dev": []}
    begin, running = time.time(), None
    check_every = max(1, steps // 6)
    for step, group in enumerate(plan[:steps], 1):
        batch = collate(group, model.device)
        loss = losses_of(model, batch).mean()
        scaler.scale(loss).backward()
        scaler.unscale_(optimizer)
        torch.nn.utils.clip_grad_norm_(weights, 1.0)
        scaler.step(optimizer)
        scaler.update()
        optimizer.zero_grad(set_to_none=True)
        pace.step()
        loss = float(loss.detach())
        running = loss if running is None else 0.95 * running + 0.05 * loss
        if step % 25 == 0:
            history["losses"].append((step, round(running, 4)))
        if step % check_every == 0 or step == steps:
            history["dev"].append((step, round(loss_on(model, checks, recipe.batch), 4)))
            history["minutes"] = round((time.time() - begin) / 60, 1)
            print(f"step {step} of {steps}: {running:.3f}, new chats {history['dev'][-1][1]:.3f}, {history['minutes']} min", flush=True)
            if log is not None:
                log.write_text(json.dumps(history, indent=1))
    model = model.merge_and_unload() if recipe.rank else model
    model.config.use_cache = True
    return model.eval(), history
