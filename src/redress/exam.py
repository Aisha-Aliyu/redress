"""The exam. All candidates get the same questions about chats that none of them has seen.

1. A tool is due. Which one, and with which details?
2. What comes next: a tool, a reply, or a pause until the customer answers?
3. Here are twenty replies from real chats. Which one belongs here?
"""

import random
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Protocol

from redress.chats import Chat, Turn
from redress.tools import Step, is_same, read_step

REPLIES = 20
PLANS = ("tool", "say", "wait")


@dataclass
class Question:
    """All that a candidate gets to see: a chat up to a point where the staff take a step."""

    chat: int
    # What the customer is going to want. Only the instructions for models without training
    # look at it, to find the right page of the handbook. The others don't get this hint.
    case: str
    turns: list[Turn]
    done: list[Step]


@dataclass
class Moment:
    """A question together with its answer. Nobody who takes the exam gets to see one."""

    question: Question
    # What the human did. None means that they waited for the customer.
    step: Step | None

    @property
    def kind(self) -> str:
        return "wait" if self.step is None else "tool" if self.step.tool else "say"


@dataclass
class Choice:
    """A question, twenty replies, and the place of the one that the human gave."""

    question: Question
    replies: list[str]
    right: int


class Candidate(Protocol):
    def use_tool(self, questions: list[Question]) -> list[Step]: ...

    def plan(self, questions: list[Question]) -> list[str]:
        """What to do next: "tool", "say" or "wait"."""


def moments(chats: Iterable[Chat]) -> list[Moment]:
    found = []
    for chat in chats:
        for number, turn in enumerate(chat.turns):
            if turn.who != "staff" or number == 0:
                continue
            for k in range(len(turn.steps) + 1):
                step = turn.steps[k] if k < len(turn.steps) else None
                found.append(Moment(Question(chat.id, chat.case, chat.turns[:number], turn.steps[:k]), step))
    return found


def choices(everything: list[Moment], number: int, seed: int = 0) -> list[Choice]:
    """The wrong replies are from other chats. A few would fit as well, so nobody gets everything right."""
    chance = random.Random(seed)
    replies = [moment for moment in everything if moment.kind == "say" and len(moment.step.text.split()) >= 4]
    found = []
    for moment in chance.sample(replies, min(number, len(replies))):
        texts, chat = [moment.step.text], moment.question.chat
        others = {it.step.text.lower() for it in replies if it.question.chat != chat} - {texts[0].lower()}
        if len(others) < REPLIES - 1:
            raise ValueError(f"The other chats don't have {REPLIES - 1} different replies. Please take more chats.")
        while len(texts) < REPLIES:
            other = chance.choice(replies)
            if other.question.chat != chat and other.step.text.lower() not in map(str.lower, texts):
                texts.append(other.step.text)
        chance.shuffle(texts)
        found.append(Choice(moment.question, texts, texts.index(moment.step.text)))
    return found


@dataclass
class Answer:
    """What a candidate did at one moment."""

    chat: int
    # What the human did, and what the candidate wanted to do: "tool", "say" or "wait".
    kind: str
    plan: str
    # The tool line of the human and the one of the candidate, if a tool was due.
    step: str = ""
    call: str = ""


def examine(candidate: Candidate, chats: list[Chat]) -> list[Answer]:
    """Gives the first two parts of the exam."""
    everything = moments(chats)
    calls = iter(candidate.use_tool([moment.question for moment in everything if moment.kind == "tool"]))
    plans = candidate.plan([moment.question for moment in everything])
    answers = []
    for moment, plan in zip(everything, plans, strict=True):
        lines = (str(moment.step), str(next(calls))) if moment.kind == "tool" else ()
        answers.append(Answer(moment.question.chat, moment.kind, plan, *lines))
    return answers


@dataclass
class Score:
    """How often something was right, and the range in which the truth lies in 95 of 100 cases."""

    right: float
    low: float
    high: float
    number: int


def score(answers: list[tuple[int, bool]], seed: int = 0) -> Score:
    """Grades answers that have the number of their chat with them.

    The range comes from drawing whole chats again and again, because the
    moments of one chat are alike.
    """
    groups: dict[int, list[bool]] = {}
    for chat, is_right in answers:
        groups.setdefault(chat, []).append(is_right)
    pairs = [(sum(group), len(group)) for group in groups.values()]
    chance = random.Random(seed)
    means = []
    for _ in range(1000):
        drawn = chance.choices(pairs, k=len(pairs))
        means.append(sum(right for right, _ in drawn) / sum(size for _, size in drawn))
    means.sort()
    return Score(sum(right for right, _ in pairs) / len(answers), means[25], means[974], len(answers))


@dataclass
class Report:
    # The right tool with the right details, and the right tool with any details.
    exact: Score
    tool: Score
    # The right plan: use a tool, say something, or wait.
    timing: Score
    # How often a tool was due and the candidate noticed, and how often it wanted one for nothing.
    noticed: float
    needless: float
    # What the staff did, and what the candidate wanted to do instead.
    plans: dict[str, dict[str, int]]
    by_tool: dict[str, tuple[int, int]]
    mistakes: list[tuple[int, str, str]]


def grade(answers: list[Answer]) -> Report:
    due = [(it, read_step(it.step), read_step(it.call)) for it in answers if it.kind == "tool"]
    right, asked, mistakes = Counter(), Counter(), []
    for it, step, call in due:
        asked[step.tool] += 1
        if is_same(step, call):
            right[step.tool] += 1
        else:
            mistakes.append((it.chat, it.step, it.call))
    wanted = [(it.kind == "tool", it.plan == "tool") for it in answers]
    plans = Counter((it.kind, it.plan) for it in answers)
    return Report(
        exact=score([(it.chat, is_same(step, call)) for it, step, call in due]),
        tool=score([(it.chat, step.tool == call.tool) for it, step, call in due]),
        timing=score([(it.chat, it.kind == it.plan) for it in answers]),
        noticed=sum(plan for is_due, plan in wanted if is_due) / len(due),
        needless=sum(plan for is_due, plan in wanted if not is_due) / (len(answers) - len(due)),
        plans={kind: {plan: plans[kind, plan] for plan in PLANS} for kind in PLANS},
        by_tool={tool: (right[tool], number) for tool, number in asked.most_common()},
        mistakes=mistakes,
    )
