from dataclasses import dataclass

import pytest

from redress.exam import REPLIES, choices, examine, grade, moments, score
from redress.tools import Step


@dataclass
class Human:
    """Does what the real staff did, and gets the last `slips` answers of each part wrong."""

    slips: int = 0

    def use_tool(self, asked):
        right = [it.step for it in asked]
        return right[: len(right) - self.slips] + [Step(tool="try-again")] * self.slips

    def plan(self, asked):
        right = [it.kind for it in asked]
        return right[: len(right) - self.slips] + ["say" if it == "tool" else "tool" for it in right[len(right) - self.slips :]]


def test_moments_never_show_what_comes_next(chats):
    asked = moments(chats[:1])
    assert [it.kind for it in asked] == ["say", "wait", "tool", "say", "wait", "tool", "say", "wait"]
    for moment in asked:
        known = [step for turn in moment.turns for step in turn.steps] + moment.done
        assert moment.step not in known


def test_a_perfect_candidate_gets_everything_right(chats):
    report = grade(examine(Human(), chats))
    for part in (report.exact, report.tool, report.timing):
        assert (part.right, part.low, part.high) == (1, 1, 1)
    assert (report.noticed, report.needless, report.mistakes) == (1, 0, [])
    assert report.plans["wait"] == {"tool": 0, "say": 0, "wait": 120}
    assert report.by_tool == {"pull-up-account": (40, 40), "offer-refund": (40, 40)}


def test_mistakes_cost_points(chats):
    report = grade(examine(Human(slips=8), chats))
    assert report.exact.right == pytest.approx(1 - 8 / 80)
    assert report.timing.right == pytest.approx(1 - 8 / (40 * 8))
    assert len(report.mistakes) == 8


def test_a_candidate_that_never_waits_loses_points(chats):
    class Chatterbox(Human):
        def plan(self, asked):
            return ["say" if it.kind == "wait" else it.kind for it in asked]

    assert grade(examine(Chatterbox(), chats)).timing.right == pytest.approx(5 / 8)


def test_two_computers_can_share_the_work(chats):
    whole = grade(examine(Human(slips=0), chats))
    shared = grade(examine(Human(), chats[0::2]) + examine(Human(), chats[1::2]))
    assert whole == shared


def test_the_right_reply_is_among_twenty_different_ones(chats):
    asked = choices(moments(chats), 60)
    for choice in asked:
        assert len({reply.lower() for reply in choice.replies}) == REPLIES
        assert choice.replies[choice.right] == choice.moment.step.text
    assert len({choice.right for choice in asked}) > 10
    assert asked == choices(moments(chats), 60)


def test_the_range_gets_wider_when_the_moments_of_a_chat_are_alike():
    mixed = score([(chat, k % 2 == 0) for chat in range(40) for k in range(8)])
    alike = score([(chat, chat % 2 == 0) for chat in range(40) for _ in range(8)])
    assert mixed.right == alike.right == 0.5
    assert (mixed.low, mixed.high) == (0.5, 0.5)
    assert alike.high - alike.low > 0.2
