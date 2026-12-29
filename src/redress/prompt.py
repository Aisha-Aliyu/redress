"""What a model without training gets to read: the best instructions that I could write."""

import random
from collections.abc import Callable
from pathlib import Path

from redress.chats import Chat, handbook, page_for
from redress.tools import MARK, TOOLS

PROMPT = (Path(__file__).parent / "prompt.txt").read_text().rstrip()

# The handbook doesn't say what the answers in the help pages are called.
ANSWERS = {
    "boots": "remove a paint stain, width of the shoe, remove gum, time to wear in, waterproof, color of the laces, "
    "size not in stock, warranty",
    "shirt": "remove a stain, how to wash it, length of the arms, width of the collar, shrinks in the wash, sizes in stock, "
    "color of the buttons, material",
    "jeans": "remove a grass stain, how often to wash, length of the legs, cost of tailoring, shrinks in the wash, "
    "dark blue or black, other sizes, ripped holes",
    "jacket": "remove a wine stain, washer or dry-clean, how often to wash, detach the hood, shrinks in the wash, sizes in stock, "
    "cold and wind, material",
    "pricing": "gift wrapping, stitching a name, overnight shipping, free shipping",
    "membership": "the levels, how to get premium, benefits, how long it lasts",
    "timing": "new collection, opening hours, annual sale, end of promo codes",
    "policy": "return policy, refund policy, canceling a subscription, late payment",
}


# These tools have a list of options, but also take other words.
OPEN = ("record-reason", "enter-details", "update-order")


def instructions(examples: list[Chat], seed: int = 0) -> Callable[[str], str]:
    """All tools, the right page of the handbook, and a whole chat about the same case.

    To find the page, it has to know the case before the chat has begun. Neither
    the trained model nor the classifier gets this hint.
    """
    pages, chance = handbook(), random.Random(seed)
    alike: dict[str, list[Chat]] = {}
    for chat in examples:
        alike.setdefault(chat.case, []).append(chat)
    # A chat that shows as many tools as possible, and isn't too long.
    models = {case: max(chance.sample(some, min(12, len(some))), key=value) for case, some in alike.items()}

    def write(case: str) -> str:
        shown = models.get(case) or models[min(models)]
        example = "\n".join(f"{'Customer' if turn.who == 'customer' else 'You'}:\n{turn}" for turn in shown.turns)
        return PROMPT.format(mark=MARK, tools=tool_list(), page=page_for(case, pages) + answers(case), example=example)

    return write


def answers(case: str) -> str:
    topic = case.split("_")[0]
    if topic not in ANSWERS:
        return ""
    questions = ANSWERS[topic].split(", ")
    kinds = [f"how_{k}" for k in range(1, 5)] + [f"other_{k}" for k in range(1, 5)] if len(questions) == 8 else [1, 2, 3, 4]
    names = [f"{topic}_{kind} ({question})" for kind, question in zip(kinds, questions, strict=True)]
    return f"\n- The names of the answers are {', '.join(names)}"


def value(chat: Chat) -> float:
    used = {step.tool for turn in chat.turns for step in turn.steps if step.tool}
    return len(used) - sum(len(str(turn)) for turn in chat.turns) / 1000


def tool_list() -> str:
    lines = []
    for name, (purpose, details, options) in TOOLS.items():
        blanks = "; ".join(f"[{detail}]" for detail in details.split("; ")) if details else ""
        line = f"{MARK} {name}: {blanks}" if blanks else f"{MARK} {name}"
        choice = f" The {details} is {'often' if name in OPEN else 'always'} one of these: {', '.join(options)}." if options else ""
        lines.append(f"{line}\n  Use it to {purpose}.{choice}")
    return "\n".join(lines)
