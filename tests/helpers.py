"""Small chats, and a tiny model that knows nothing, so that no test needs a download from Hugging Face."""

import torch
from tokenizers import Tokenizer, decoders, models, pre_tokenizers, trainers
from transformers import LlamaConfig, LlamaForCausalLM, PreTrainedTokenizerFast

from redress.chats import Chat, Turn
from redress.model import END, START
from redress.tools import Step


def customer(*texts: str) -> Turn:
    return Turn("customer", [Step(text=text) for text in texts])


def staff(*steps: Step | str) -> Turn:
    return Turn("staff", [Step(text=step) if isinstance(step, str) else step for step in steps])


def use(tool: str, *details: str) -> Step:
    return Step(tool=tool, details=details)


def small_chats(number: int = 40) -> list[Chat]:
    """Every chat has another customer and another amount, so no reply and no tool line comes twice."""
    names = [
        f"{first} {last}"
        for first in ("ada", "ben", "chi", "dan", "eve", "fay", "gus", "hal")
        for last in ("obi", "lee", "roy", "cox", "day")
    ]
    chats = []
    for k, name in enumerate(names[:number]):
        first = name.split()[0].title()
        chats.append(
            Chat(
                k,
                "return_size",
                [
                    customer("Hi! My jeans are too small."),
                    staff(f"Sorry to hear that, may I have the name of customer {k}?"),
                    customer(name.title()),
                    staff(use("pull-up-account", name), f"Thank you {first}, and how much did you pay for them?"),
                    customer(f"I paid ${20 + k}."),
                    staff(use("offer-refund", str(20 + k)), f"You get ${20 + k} back in a few days, {first}."),
                    customer("Thanks!"),
                ],
            )
        )
    return chats


def tiny_tokenizer(texts: list[str], size: int = 2000) -> PreTrainedTokenizerFast:
    tokenizer = Tokenizer(models.BPE())
    tokenizer.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
    tokenizer.decoder = decoders.ByteLevel()
    alphabet = pre_tokenizers.ByteLevel.alphabet()
    trainer = trainers.BpeTrainer(
        vocab_size=size, special_tokens=["<|endoftext|>", START, END], initial_alphabet=alphabet, show_progress=False
    )
    tokenizer.train_from_iterator(texts, trainer)
    return PreTrainedTokenizerFast(tokenizer_object=tokenizer, eos_token=END, pad_token="<|endoftext|>")


def tiny_model(tokenizer, width: int = 64, layers: int = 2) -> LlamaForCausalLM:
    torch.manual_seed(0)
    config = LlamaConfig(
        vocab_size=len(tokenizer),
        hidden_size=width,
        intermediate_size=3 * width,
        num_hidden_layers=layers,
        num_attention_heads=max(2, width // 32),
        max_position_embeddings=4096,
        tie_word_embeddings=True,
    )
    return LlamaForCausalLM(config).eval()
