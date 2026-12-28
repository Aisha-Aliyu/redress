"""The exam. All candidates get the same moments from chats that none of them has seen.

1. A tool is due. Which one, and with which details?
2. Is it time for a tool at all, or should the staff talk or wait?
3. Here are twenty replies from real chats. Which one belongs here?
"""

import random
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Protocol

from redress.chats import Chat, Turn
from redress.tools import Step, is_same

REPLIES = 20


@dataclass
class Moment:
    """A point in a chat where the staff take a step."""

    chat: Chat
    turns: list[Turn]
    done: list[Step]
    # What the human did. None means that they waited for the customer.
    step: Step | None

    @property
    def kind(self) -> str:
        return "wait" if self.step is None else "tool" if self.step.tool else "say"


@dataclass
class Choice:
    """A moment, twenty replies, and the place of the one that the human gave."""

    moment: Moment
    replies: list[str]
    right: int


class Candidate(Protocol):
    def use_tool(self, moments: list[Moment]) -> list[Step]: ...

    def plan(self, moments: list[Moment]) -> list[str]:
        """What to do next: "tool", "say" or "wait"."""

    def pick(self, choices: list[Choice]) -> list[int] | None:
        """The places of the replies that fit best. None if the candidate can't read replies."""


def moments(chats: Iterable[Chat]) -> list[Moment]:
    found = []
    for chat in chats:
        for number, turn in enumerate(chat.turns):
            if turn.who != "staff" or number == 0:
                continue
            for k in range(len(turn.steps) + 1):
                step = turn.steps[k] if k < len(turn.steps) else None
                found.append(Moment(chat, chat.turns[:number], turn.steps[:k], step))
    return found


def choices(everything: list[Moment], number: int, seed: int = 0) -> list[Choice]:
    """The wrong replies are from other chats. A few would fit as well, so nobody gets everything right."""
    chance = random.Random(seed)
    replies = [moment for moment in everything if moment.kind == "say" and len(moment.step.text.split()) >= 4]
    found = []
    for moment in chance.sample(replies, min(number, len(replies))):
        texts = [moment.step.text]
        while len(texts) < REPLIES:
            other = chance.choice(replies)
            if other.chat is not moment.chat and other.step.text.lower() not in map(str.lower, texts):
                texts.append(other.step.text)
        chance.shuffle(texts)
        found.append(Choice(moment, texts, texts.index(moment.step.text)))
    return found


@dataclass
class Score:
    """How often something was right, and the range in which the truth lies in 95 of 100 cases."""

    right: float
    low: float
    high: float
    number: int


def share(answers: list[bool], of: list[Moment], seed: int = 0) -> Score:
    """Draws whole chats again and again, because moments of the same chat are alike."""
    groups: dict[int, list[bool]] = {}
    for answer, moment in zip(answers, of, strict=True):
        groups.setdefault(moment.chat.id, []).append(answer)
    pairs = [(sum(group), len(group)) for group in groups.values()]
    chance = random.Random(seed)
    means = []
    for _ in range(1000):
        drawn = chance.choices(pairs, k=len(pairs))
        means.append(sum(right for right, _ in drawn) / sum(size for _, size in drawn))
    means.sort()
    return Score(sum(answers) / len(answers), means[25], means[974], len(answers))


@dataclass
class Report:
    # The right tool with the right details, and the right tool with any details.
    exact: Score
    tool: Score
    timing: Score
    reply: Score | None
    # How often a tool was due and the candidate noticed, and how often it wanted one for nothing.
    noticed: float
    needless: float
    by_tool: dict[str, tuple[int, int]] = field(default_factory=dict)
    mistakes: list[tuple[int, str, str]] = field(default_factory=list)


def examine(candidate: Candidate, chats: list[Chat], number: int | None = None, seed: int = 0) -> Report:
    """Gives the whole exam, or a sample with `number` questions in each part. Part three always is a sample."""
    everything = moments(chats)
    due = [moment for moment in everything if moment.kind == "tool"]
    picks = choices(everything, number or 1000, seed)
    if number is not None:
        chance = random.Random(seed)
        due = chance.sample(due, min(number, len(due)))
        everything = chance.sample(everything, min(number, len(everything)))

    calls = candidate.use_tool(due)
    exact = [is_same(moment.step, call) for moment, call in zip(due, calls, strict=True)]
    right, asked = Counter(), Counter()
    for moment, is_right in zip(due, exact, strict=True):
        asked[moment.step.tool] += 1
        right[moment.step.tool] += is_right

    plans = [plan == "tool" for plan in candidate.plan(everything)]
    truth = [moment.kind == "tool" for moment in everything]
    noticed = [plan for plan, is_due in zip(plans, truth, strict=True) if is_due]
    needless = [plan for plan, is_due in zip(plans, truth, strict=True) if not is_due]

    picked = candidate.pick(picks)
    return Report(
        exact=share(exact, due),
        tool=share([moment.step.tool == call.tool for moment, call in zip(due, calls, strict=True)], due),
        timing=share([plan == is_due for plan, is_due in zip(plans, truth, strict=True)], everything),
        reply=picked and share([it == pick.right for it, pick in zip(picked, picks, strict=True)], [it.moment for it in picks]),
        noticed=sum(noticed) / max(1, len(noticed)),
        needless=sum(needless) / max(1, len(needless)),
        by_tool={tool: (right[tool], number) for tool, number in asked.most_common()},
        mistakes=[(it.chat.id, str(it.step), str(call)) for it, call, ok in zip(due, calls, exact, strict=True) if not ok][:60],
    )
