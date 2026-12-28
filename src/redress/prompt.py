"""What a model without training gets to read: the best instructions that I could write."""

import random
from collections.abc import Callable
from pathlib import Path

from redress.chats import Chat, handbook, page_for
from redress.tools import MARK, TOOLS

PROMPT = (Path(__file__).parent / "prompt.txt").read_text().rstrip()


def instructions(examples: list[Chat], seed: int = 0) -> Callable[[Chat], str]:
    """All tools, the right page of the handbook, and a whole chat about the same case."""
    pages, chance = handbook(), random.Random(seed)
    alike: dict[str, list[Chat]] = {}
    for chat in examples:
        alike.setdefault(chat.case, []).append(chat)
    # A chat that shows as many tools as possible, and isn't too long.
    models = {case: max(chance.sample(some, min(12, len(some))), key=value) for case, some in alike.items()}

    def write(chat: Chat) -> str:
        shown = models.get(chat.case) or models[min(models)]
        example = "\n".join(f"{'Customer' if turn.who == 'customer' else 'You'}:\n{turn}" for turn in shown.turns)
        return PROMPT.format(mark=MARK, tools=tool_list(), page=page_for(chat.case, pages), example=example)

    return write


def value(chat: Chat) -> float:
    used = {step.tool for turn in chat.turns for step in turn.steps if step.tool}
    return len(used) - sum(len(str(turn)) for turn in chat.turns) / 1000


def tool_list() -> str:
    lines = []
    for name, (purpose, details, options) in TOOLS.items():
        line = f"{MARK} {name}: {details}" if details else f"{MARK} {name}"
        lines.append(f"{line}   ({purpose}{'; options: ' + ', '.join(options) if options else ''})")
    return "\n".join(lines)
