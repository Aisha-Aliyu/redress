import math
import subprocess
import sys
import threading
from collections import defaultdict
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import pytest

from redress.exam import moments
from redress.model import before_step
from redress.packed import Packed
from redress.prompt import instructions
from redress.tools import Step

MARK, END, WORD = 5, 2, 9


def questions(chats) -> list:
    return [moment.question for moment in moments(chats)]


class Fake(Packed):
    """Has a server that writes down what it was asked."""

    def __init__(self, chances=None, **options):
        self.system = options.get("system", lambda case: "Be nice.")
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


def test_every_chat_stays_with_one_reader(chats):
    server = Fake(system=lambda case: f"This is {case}.")
    server.plan([replace(it, case=f"chat {it.chat}") for it in questions(chats)])
    readers = defaultdict(set)
    for slot, prompts in server.asked.items():
        for prompt in prompts:
            readers[prompt[prompt.index("This is chat") : prompt.index("<|im_end|>")]].add(slot)
    assert len(readers) == len(chats)
    assert all(len(slots) == 1 for slots in readers.values())
    assert set.union(*readers.values()) == {0, 1, 2}


def test_it_reads_a_chat_in_order(chats):
    server = Fake()
    server.plan(questions(chats))
    prompts = {prompt for slot in server.asked.values() for prompt in slot}
    assert {before_step(it.turns, it.done, "Be nice.") for it in questions(chats)} <= prompts
    for slot in server.asked.values():
        for before, after in pairwise(slot):
            goes_on = after.startswith(before[: before.rindex("<|im_start|>assistant")])
            assert goes_on or after.count("<|im_start|>") < before.count("<|im_start|>")


def test_the_plan_adds_up_all_words(chats):
    asked = questions(chats)[:3]
    assert Fake({MARK: 0.4, WORD: 0.1, END: 0.05}).plan(asked) == ["say"] * 3
    assert Fake({MARK: 0.6, WORD: 0.1, END: 0.05}).plan(asked) == ["tool"] * 3
    assert Fake({MARK: 0.1, WORD: 0.1, END: 0.7}).plan(asked) == ["wait"] * 3


def test_a_turn_ends_right_after_its_last_word(chats):
    def chances(prompt):
        return {END: 0.9} if prompt.endswith("?") else {END: 0.01}

    asked = questions(chats)[:2]
    assert asked[1].done[0].text.endswith("?")
    assert Fake(chances).plan(asked) == ["say", "wait"]


def test_a_tool_line_ends_at_the_end_of_the_line(chats):
    assert Fake().use_tool(questions(chats)[2:3]) == [Step(tool="offer-refund", details=("49",))]


def test_a_model_without_training_gets_instructions_and_an_empty_thought(chats):
    server = Fake(system=instructions(chats), lead="<think></think>")
    server.plan(questions(chats)[2:3])
    ((prompt,),) = server.asked.values()
    assert "> offer-refund: [amount in dollars]\n  Use it to send money back." in prompt
    assert "> pull-up-account: " in prompt
    assert "Product Defect" in prompt
    assert prompt.count("<|im_start|>assistant\n<think></think>") == prompt.count("<|im_start|>assistant")


def test_an_answer_ends_when_the_model_repeats_itself(chats):
    server = Fake({MARK: 0.9})
    assert server.answer(chats[0].case, chats[0].turns[:1]) == [Step(tool="offer-refund", details=("49",))]


def test_a_customer_always_gets_an_answer(chats):
    assert Fake({END: 0.9}).answer(chats[0].case, chats[0].turns[:1]) == [Step(text="Hi offer-refund: 49")]


SERVER = """#!{python}
import http.server, json, sys

class Answer(http.server.BaseHTTPRequestHandler):
    def do_GET(self): self.say({{"status": "ok"}})
    def do_POST(self): self.say({{"tokens": {tokens}}})
    def log_message(self, *_): pass
    def say(self, what):
        self.send_response(200); self.end_headers(); self.wfile.write(json.dumps(what).encode())

if {tokens} is None: sys.exit(1)
http.server.HTTPServer(("127.0.0.1", int(sys.argv[sys.argv.index("--port") + 1])), Answer).serve_forever()
"""


@pytest.fixture
def server(tmp_path, monkeypatch):
    """Puts a small server in the place of llama.cpp, and gives back all that were started."""
    started = []

    class Watched(subprocess.Popen):
        def __init__(self, *args, **options):
            super().__init__(*args, **options)
            started.append(self)

    monkeypatch.setattr("redress.packed.programs", lambda: tmp_path)
    monkeypatch.setattr("redress.packed.subprocess.Popen", Watched)

    def write(tokens: list[int] | None) -> list[subprocess.Popen]:
        file = tmp_path / "llama-server"
        file.write_text(SERVER.format(python=sys.executable, tokens=tokens))
        file.chmod(0o755)
        return started

    return write


def test_two_models_never_share_a_server(server):
    started = server([7])
    with Packed(Path("one.gguf")) as one, Packed(Path("two.gguf")) as two:
        assert one.port != two.port
        assert one.mark == two.mark == 7
    assert all(it.poll() is not None for it in started)


def test_a_server_that_stops_is_noticed(server):
    server(None)
    with pytest.raises(RuntimeError, match="stopped before it was ready"):
        Packed(Path("nothing.gguf"))


def test_no_server_is_left_behind_when_something_goes_wrong(server):
    (_, *started) = [None, *server([7, 8])]
    with pytest.raises(ValueError, match="too many values"):
        Packed(Path("odd.gguf"))
    assert started == []
    assert all(it.poll() is not None for it in server([7]))
