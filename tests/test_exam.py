from dataclasses import dataclass

import pytest

from redress.chats import Chat
from redress.exam import REPLIES, Question, choices, examine, grade, moments, score
from redress.tools import Step


def place(question: Question) -> tuple[int, int, int]:
    return question.chat, len(question.turns), len(question.done)


@dataclass
class Human:
    """Does what the real staff did, and gets the last `slips` answers of each part wrong."""

    chats: list[Chat]
    slips: int = 0

    def __post_init__(self):
        # The questions don't give the answers away, so this one has to know them already.
        self.known = {place(it.question): it for it in moments(self.chats)}

    def use_tool(self, questions):
        right = [self.known[place(it)].step for it in questions]
        return right[: len(right) - self.slips] + [Step(tool="try-again")] * self.slips

    def plan(self, questions):
        right = [self.known[place(it)].kind for it in questions]
        return right[: len(right) - self.slips] + ["say" if it == "tool" else "tool" for it in right[len(right) - self.slips :]]


def test_a_question_shows_everything_before_it_and_nothing_else(chats):
    chat = chats[0]
    asked = moments([chat])
    assert [it.kind for it in asked] == ["say", "wait", "tool", "say", "wait", "tool", "say", "wait"]
    places = [(1, 0), (1, 1), (3, 0), (3, 1), (3, 2), (5, 0), (5, 1), (5, 2)]
    assert [it.question for it in asked] == [
        Question(chat.id, chat.case, chat.turns[:turn], chat.turns[turn].steps[:done]) for turn, done in places
    ]


def test_no_candidate_gets_to_see_an_answer(chats):
    class Spy(Human):
        def use_tool(self, questions):
            assert all(type(it) is Question for it in questions)
            return super().use_tool(questions)

        def plan(self, questions):
            assert all(type(it) is Question for it in questions)
            return super().plan(questions)

    examine(Spy(chats), chats)
    for name in ("step", "kind", "right"):
        assert not hasattr(moments(chats)[0].question, name)


def test_a_perfect_candidate_gets_everything_right(chats):
    report = grade(examine(Human(chats), chats))
    for part in (report.exact, report.tool, report.timing):
        assert (part.right, part.low, part.high) == (1, 1, 1)
    assert (report.noticed, report.needless, report.mistakes) == (1, 0, [])
    assert report.plans["wait"] == {"tool": 0, "say": 0, "wait": 120}
    assert report.by_tool == {"pull-up-account": (40, 40), "offer-refund": (40, 40)}


def test_mistakes_cost_points(chats):
    report = grade(examine(Human(chats, slips=8), chats))
    assert report.exact.right == pytest.approx(1 - 8 / 80)
    assert report.timing.right == pytest.approx(1 - 8 / (40 * 8))
    assert len(report.mistakes) == 8


def test_a_candidate_that_never_waits_loses_points(chats):
    class Chatterbox(Human):
        def plan(self, questions):
            return ["say" if kind == "wait" else kind for kind in super().plan(questions)]

    assert grade(examine(Chatterbox(chats), chats)).timing.right == pytest.approx(5 / 8)


def test_two_computers_can_share_the_work(chats):
    human = Human(chats)
    whole = grade(examine(human, chats))
    shared = grade(examine(human, chats[0::2]) + examine(human, chats[1::2]))
    assert whole == shared


def test_the_right_reply_is_among_twenty_different_ones(chats):
    asked = choices(moments(chats), 60)
    said = {place(it.question): it.step for it in moments(chats)}
    for choice in asked:
        assert len({reply.lower() for reply in choice.replies}) == REPLIES
        assert choice.replies[choice.right] == said[place(choice.question)].text
    assert len({choice.right for choice in asked}) > 10
    assert asked == choices(moments(chats), 60)


def test_a_few_chats_are_not_enough_for_twenty_replies(chats):
    with pytest.raises(ValueError, match="take more chats"):
        choices(moments(chats[:9]), 60)
    assert choices(moments(chats[:10]), 60)


def test_the_range_gets_wider_when_the_moments_of_a_chat_are_alike():
    mixed = score([(chat, k % 2 == 0) for chat in range(40) for k in range(8)])
    alike = score([(chat, chat % 2 == 0) for chat in range(40) for _ in range(8)])
    assert mixed.right == alike.right == 0.5
    assert (mixed.low, mixed.high) == (0.5, 0.5)
    assert alike.high - alike.low > 0.2
