import io
import random
import re
import time
import urllib.request

import pytest

from redress.chats import FIRST_NAMES, LAST_NAMES, clean, download, handbook, leave_gaps, load, page_for, rename
from redress.tools import TOOLS

PERSON = {"customer_name": "Norman Bouchard", "username": "nbouchard534", "email": "normanb12@email.com"}


@pytest.fixture(scope="module")
def parts():
    return {part: load(part) for part in ("train", "dev", "test")}


def everything(chats) -> str:
    return "\n".join(str(turn) for chat in chats for turn in chat.turns)


def test_a_busy_server_gets_asked_again(monkeypatch):
    pauses, answers = [], [OSError("busy"), OSError("busy"), io.BytesIO(b"chats")]

    def urlopen(address, timeout):
        answer = answers.pop(0)
        if isinstance(answer, OSError):
            raise answer
        return answer

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(time, "sleep", pauses.append)
    assert download("https://example.com") == b"chats"
    assert pauses == [5, 15]


def test_no_chat_is_in_two_parts(parts):
    ids = [chat.id for chats in parts.values() for chat in chats]
    assert len(ids) == len(set(ids)) > 9_900


def test_every_tool_line_is_one_that_the_shop_knows(parts):
    for chats in parts.values():
        for chat in chats:
            for turn in chat.turns:
                assert all(step.tool in TOOLS for step in turn.steps if step.tool)
                assert turn.who == "staff" or not any(step.tool for step in turn.steps)


def test_the_name_of_the_real_shop_is_gone(parts):
    assert not re.search(r"(?i:\b_?acme)|[a-z]Acme", everything(parts["train"]))


def test_every_case_has_a_page_in_the_handbook(parts):
    pages = handbook()
    assert len(pages) == 55
    for chats in parts.values():
        assert all(page_for(chat.case, pages) for chat in chats)
    assert page_for("shirt_how_4", pages) == pages["shirt"]
    assert page_for("status_shipping_question", pages) == pages["status_shipping_question"]
    assert page_for("status_questions", pages) == pages["status"]


def test_a_new_name_is_new_everywhere():
    swap = rename(PERSON, random.Random(0), is_training=True)
    text = swap("Norman Bouchard, NORMAN, nbouchard534, normanb12@email.com. A normandy coat.")
    first, last = text.split(",")[0].split()
    assert first.lower() in FIRST_NAMES
    assert last.lower() in LAST_NAMES
    assert f"{first[0].lower()}{last.lower()}534" in text
    assert f"{first.lower()}{last[0].lower()}12@email.com" in text
    assert "normandy coat" in text
    assert not re.search(r"\bnorman\b|bouchard", text, re.IGNORECASE)


def test_the_new_names_of_the_exam_never_come_up_in_training():
    def drawn(is_training: bool) -> set[str]:
        chance = random.Random(1)
        return {rename(PERSON, chance, is_training)("Norman Bouchard").lower() for _ in range(3000)}

    seen, unseen = drawn(True), drawn(False)
    assert not {name.split()[0] for name in seen} & {name.split()[0] for name in unseen}
    assert not {name.split()[1] for name in seen} & {name.split()[1] for name in unseen}


def test_the_loaded_chats_of_the_exam_have_other_names_than_the_training():
    def names(part: str) -> set[str]:
        steps = [step for chat in load(part, renamed=1.0) for turn in chat.turns for step in turn.steps]
        words = {word for step in steps if step.tool == "pull-up-account" for it in step.details for word in it.split()}
        return words & {*FIRST_NAMES, *LAST_NAMES}

    seen = names("train")
    for part in ("dev", "test"):
        assert len(names(part)) > 20
        assert not names(part) & seen


def test_what_only_the_computer_can_know_becomes_a_gap():
    assert leave_gaps("Your code is 7X4KD, enjoy!", {"promo-code"}) == "Your code is {code}, enjoy!"
    assert leave_gaps("The new password is k2x9s0dn3ab", {"make-password"}) == "The new password is {password}"
    assert leave_gaps("Order 7X4KD is on its way", set()) == "Order 7X4KD is on its way"


def test_clean_text_is_never_taken_for_a_tool():
    assert clean("> AcmeBrands\u2019  jeans ") == "Redress' jeans"


@pytest.mark.parametrize("text", ["Acme brands", "www.acmebrands.com/faq", "AcmeCorp", "acme", "_Acme_", "Acme Inc"])
def test_the_shop_has_one_name(text):
    assert clean(f"Welcome to {text}! I could help") == "Welcome to Redress! I could help"
    assert clean(f"{text} could help") == "Redress could help"
