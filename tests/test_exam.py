from dataclasses import dataclass

import pytest

from redress.exam import REPLIES, Score, choices, examine, moments, share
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
        return right[: len(right) - self.slips] + [{"tool": "say"}.get(it, "tool") for it in right[len(right) - self.slips :]]

    def pick(self, asked):
        right = [it.right for it in asked]
        return right[: len(right) - self.slips] + [(it + 1) % REPLIES for it in right[len(right) - self.slips :]]


def test_moments_never_show_what_comes_next(chats):
    asked = moments(chats[:1])
    assert [it.kind for it in asked] == ["say", "wait", "tool", "say", "wait", "tool", "say", "wait"]
    for moment in asked:
        known = [step for turn in moment.turns for step in turn.steps] + moment.done
        assert moment.step not in known


def test_a_perfect_candidate_gets_everything_right(chats):
    report = examine(Human(), chats)
    for score in (report.exact, report.tool, report.timing, report.reply):
        assert (score.right, score.low, score.high) == (1, 1, 1)
    assert (report.noticed, report.needless, report.mistakes) == (1, 0, [])


def test_mistakes_cost_points(chats):
    report = examine(Human(slips=8), chats)
    assert report.exact.right == pytest.approx(1 - 8 / 80)
    assert report.timing.right == pytest.approx(1 - 8 / (40 * 8))
    assert report.reply.right == pytest.approx(1 - 8 / report.reply.number)
    assert len(report.mistakes) == 8


def test_the_right_reply_is_among_twenty_different_ones(chats):
    asked = choices(moments(chats), 60)
    for pick in asked:
        assert len({reply.lower() for reply in pick.replies}) == REPLIES
        assert pick.replies[pick.right] == pick.moment.step.text
    assert len({pick.right for pick in asked}) > 10


def test_everybody_gets_the_same_questions(chats):
    seen = []

    class Spy(Human):
        def use_tool(self, asked):
            seen.append([str(it.step) for it in asked])
            return super().use_tool(asked)

    examine(Spy(), chats, 20)
    examine(Spy(), chats, 20)
    assert seen[0] == seen[1]
    assert len(seen[0]) == 20


def test_the_range_gets_wider_when_moments_come_from_few_chats(chats):
    many = moments(chats)
    answers = [k % 2 == 0 for k in range(len(many))]
    by_chat = [it.chat.id % 2 == 0 for it in many]
    narrow, wide = share(answers, many), share(by_chat, many)
    assert narrow.right == wide.right == 0.5
    assert wide.high - wide.low > 3 * (narrow.high - narrow.low)
    assert isinstance(wide, Score)
