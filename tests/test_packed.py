import math
import threading
from collections import defaultdict
from itertools import pairwise

from redress.exam import moments
from redress.model import before_step
from redress.packed import Packed
from redress.prompt import instructions
from redress.tools import Step

MARK, END, WORD = 5, 2, 9


class Fake(Packed):
    """Has a server that writes down what it was asked."""

    def __init__(self, chances=None, **options):
        self.system = options.get("system", lambda chat: "Be nice.")
        self.lead, self.together = options.get("lead", ""), 3
        self.mark, self.end = MARK, END
        self.chances = chances or {}
        self.asked = defaultdict(list)
        self.lock = threading.Lock()

    def ask(self, what, **question):
        with self.lock:
            self.asked[question.get("id_slot")].append(question["prompt"])
        chances = self.chances(question["prompt"]) if callable(self.chances) else self.chances
        top = [{"id": token, "token": "Hi", "logprob": math.log(chance)} for token, chance in {WORD: 0.01, **chances}.items()]
        return {"content": " offer-refund: 49\nBye", "completion_probabilities": [{"top_logprobs": top}]}


def test_it_reads_a_chat_in_order_and_with_one_reader(chats):
    server = Fake()
    server.plan(moments(chats))
    prompts = {prompt for slot in server.asked.values() for prompt in slot}
    assert {before_step(it.turns, it.done, "Be nice.") for it in moments(chats)} <= prompts
    for slot in server.asked.values():
        for before, after in pairwise(slot):
            goes_on = after.startswith(before[: before.rindex("<|im_start|>assistant")])
            assert goes_on or after.count("<|im_start|>") < before.count("<|im_start|>")


def test_the_plan_adds_up_all_words(chats):
    asked = moments(chats)[:3]
    assert Fake({MARK: 0.4, WORD: 0.1, END: 0.05}).plan(asked) == ["say"] * 3
    assert Fake({MARK: 0.6, WORD: 0.1, END: 0.05}).plan(asked) == ["tool"] * 3
    assert Fake({MARK: 0.1, WORD: 0.1, END: 0.7}).plan(asked) == ["wait"] * 3


def test_a_turn_ends_right_after_its_last_word(chats):
    def chances(prompt):
        return {END: 0.9} if prompt.endswith("?") else {END: 0.01}

    asked = moments(chats)[:2]
    assert asked[1].done[0].text.endswith("?")
    assert Fake(chances).plan(asked) == ["say", "wait"]


def test_a_tool_line_ends_at_the_end_of_the_line(chats):
    assert Fake().use_tool(moments(chats)[2:3]) == [Step(tool="offer-refund", details=("49",))]


def test_a_model_without_training_gets_instructions_and_an_empty_thought(chats):
    server = Fake(system=instructions(chats), lead="<think></think>")
    server.plan(moments(chats)[2:3])
    ((prompt,),) = server.asked.values()
    assert "> offer-refund: [amount in dollars]\n  Use it to send money back." in prompt
    assert "> pull-up-account: " in prompt
    assert "Product Defect" in prompt
    assert prompt.count("<|im_start|>assistant\n<think></think>") == prompt.count("<|im_start|>assistant")


def test_an_answer_ends_when_the_model_repeats_itself(chats):
    server = Fake({MARK: 0.9})
    assert server.answer(chats[0], chats[0].turns[:1]) == [Step(tool="offer-refund", details=("49",))]


def test_a_customer_always_gets_an_answer(chats):
    assert Fake({END: 0.9}).answer(chats[0], chats[0].turns[:1]) == [Step(text="Hi offer-refund: 49")]
