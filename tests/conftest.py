import pytest
from helpers import small_chats, tiny_model, tiny_tokenizer

from redress.model import SYSTEM


@pytest.fixture(scope="session")
def chats():
    return small_chats()


@pytest.fixture(scope="session")
def tokenizer(chats):
    return tiny_tokenizer([SYSTEM, *(str(turn) for chat in chats for turn in chat.turns)], 600)


@pytest.fixture
def model(tokenizer):
    return tiny_model(tokenizer)
