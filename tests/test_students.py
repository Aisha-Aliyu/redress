import pytest
import torch

from redress.exam import choices, moments
from redress.model import decide
from redress.students import Student, instructions


@pytest.fixture
def student(model, tokenizer):
    return Student(model, tokenizer)


def test_a_batch_gives_the_same_answers_as_one_at_a_time(model, tokenizer, chats):
    asked = moments(chats)[:60]
    together, alone = Student(model, tokenizer, batch=20_000), Student(model, tokenizer, batch=1)
    assert together.use_tool(asked[:20]) == alone.use_tool(asked[:20])
    assert together.plan(asked) == alone.plan(asked)


def test_the_plan_comes_from_the_chances_of_the_next_token(student, chats):
    for moment in moments(chats)[:10]:
        ids = torch.tensor([student.tokens(student.before(moment))])
        chances = student.model(ids).logits[0, -1].detach().softmax(-1)
        (mark,) = student.tokens(">")
        assert student.plan([moment]) == [decide(float(chances[mark]), float(chances[student.end]))]


def test_a_pick_is_the_reply_with_the_most_likely_words(student, chats):
    for pick in choices(moments(chats), 5):
        start = student.tokens(student.before(pick.moment))
        means = []
        for reply in pick.replies:
            words = student.tokens(reply)
            logits = student.model(torch.tensor([start + words])).logits[0].detach().log_softmax(-1)
            means.append(sum(float(logits[len(start) + k - 1, word]) for k, word in enumerate(words)) / len(words))
        assert student.pick([pick]) == [means.index(max(means))]


def test_the_instructions_show_the_tools_the_page_and_an_example(chats):
    text = instructions(chats)(chats[0])
    assert "> offer-refund: amount in dollars   (send money back)" in text
    assert "Product Defect: Returned Purchase" in text or "Size" in text
    assert "> pull-up-account: " in text
    assert text.endswith("Now it is your turn.")
