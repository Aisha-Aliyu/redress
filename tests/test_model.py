import pytest
from helpers import tiny_tokenizer

from redress.chats import load
from redress.model import SYSTEM, before_step, decide, encode, first_line
from redress.work import check_borders


def test_a_model_learns_the_words_of_the_staff_and_nothing_else(chats, tokenizer):
    ids, labels = encode(tokenizer, chats[0])
    learned = tokenizer.decode([it for it in labels if it != -100])
    assert learned == "".join(f"{turn}<|im_end|>" for turn in chats[0].turns if turn.who == "staff")
    assert all(label in (-100, token) for token, label in zip(ids, labels, strict=True))
    assert "too small" in tokenizer.decode(ids)


def test_the_text_of_a_chat():
    text = before_step(load("dev")[0].turns[:1], [])
    assert text.startswith(f"<|im_start|>system\n{SYSTEM}<|im_end|>\n<|im_start|>")
    assert text.endswith("<|im_end|>\n<|im_start|>assistant\n")


def test_the_same_tokens_in_training_and_at_work():
    chats = load("dev")[:150]
    tokenizer = tiny_tokenizer([SYSTEM, *(str(turn) for chat in chats for turn in chat.turns)])
    check_borders(tokenizer, chats)


@pytest.mark.parametrize(
    ("tool", "wait", "plan"),
    [(0.6, 0.1, "tool"), (0.1, 0.6, "wait"), (0.3, 0.2, "say"), (0.4, 0.05, "say"), (0.0, 0.0, "say")],
)
def test_words_count_together(tool, wait, plan):
    assert decide(tool, wait) == plan


def test_only_the_first_step_counts():
    assert first_line(" offer-refund: 49\nThere you go!<|im_end|>") == " offer-refund: 49"
    assert first_line("Hello<|im_end|>\n<|im_start|>user") == "Hello"
