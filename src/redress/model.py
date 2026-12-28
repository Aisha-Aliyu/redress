"""Turns chats into tokens. The same text goes into training, into the exam and into the website."""

from redress.chats import Chat, Turn
from redress.tools import Step

START, END = "<|im_start|>", "<|im_end|>"
ROLES = {"customer": "user", "staff": "assistant"}

# All that the trained model gets to know. The rest it has learned.
SYSTEM = "You work at the support desk of Redress, a clothes shop."
# In most of the real chats, the staff say hello first. The website does the same.
GREETING = "Hello, how can I help you today?"


def opening(system: str) -> str:
    return f"{START}system\n{system}{END}\n"


def heading(who: str) -> str:
    return f"{START}{ROLES[who]}\n"


def before_step(turns: list[Turn], done: list[Step], system: str = SYSTEM, lead: str = "") -> str:
    """The chat up to the moment when the staff take their next step.

    `lead` comes before everything that the staff write. Only models without
    training need it.
    """
    text = opening(system)
    for turn in turns:
        text += f"{heading(turn.who)}{lead if turn.who == 'staff' else ''}{turn}{END}\n"
    return text + heading("staff") + lead + "".join(f"{step}\n" for step in done)


def encode(tokenizer, chat: Chat, system: str = SYSTEM) -> tuple[list[int], list[int]]:
    """The tokens of a chat, and the ones to learn from: only what the staff do, never the customer's words."""

    def tokens(text: str) -> list[int]:
        return tokenizer.encode(text, add_special_tokens=False)

    ids = tokens(opening(system))
    labels = [-100] * len(ids)
    for turn in chat.turns:
        head, body, rest = tokens(heading(turn.who)), tokens(f"{turn}{END}"), tokens("\n")
        ids += head + body + rest
        labels += [-100] * len(head) + (body if turn.who == "staff" else [-100] * len(body)) + [-100] * len(rest)
    return ids, labels


def first_line(text: str) -> str:
    """What a model wrote, up to the end of its first step."""
    return text.split(END)[0].split("\n")[0]


def decide(tool: float, wait: float) -> str:
    """What to do next, from the chances that a tool line starts or that the turn ends.

    The single most likely token would be the wrong thing to look at. There is
    one way to start a tool line, but hundreds of words that can start a reply,
    and they share their chances.
    """
    chances = {"tool": tool, "wait": wait, "say": 1 - tool - wait}
    return max(chances, key=chances.get)
