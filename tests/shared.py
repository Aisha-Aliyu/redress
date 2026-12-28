"""The website builds its prompts in JavaScript. This writes examples from the Python code, and the tests on both sides use them.

Run `uv run python tests/shared.py` after a change of the text format.
"""

import json
from pathlib import Path

from helpers import customer, staff, use

from redress.cli import plain
from redress.model import GREETING, before_step, decide, first_line
from redress.tools import read_step

FILE = Path(__file__).parent.parent / "site/test/shared.json"

TALK = [
    customer("Hi!", "My jeans are too small."),
    staff("Sorry to hear that. May I have your name?"),
    customer("Ada Obi"),
    staff(use("pull-up-account", "ada obi"), "Thank you, Ada.", use("ask-the-oracle")),
    customer("I paid $49."),
]
DONE = [use("verify-identity", "ada obi", "x1", "1 Main St, Lagos, NY 10001"), *staff("Let me see.").steps]
LINES = [
    "> offer-refund: $49.",
    ">promo-code",
    "> verify-identity: Ada Obi; x1; ",
    "> Enter-Details: 1 Main St,  Lagos",
    "I can offer you a refund: $49",
    " Hello there!<|im_end|>\n<|im_start|>user",
    "> shipping-status: In  Transit\nThank you",
]
CHANCES = [(0.6, 0.1), (0.1, 0.6), (0.3, 0.2), (0.4, 0.05), (0.0, 0.0), (0.5, 0.5)]


def make() -> str:
    talks = [(TALK[:1], []), (TALK[:3], DONE[:1]), (TALK, DONE)]
    examples = {
        "greeting": GREETING,
        "prompts": [
            {
                "turns": [{"who": turn.who, "steps": [plain(step) for step in turn.steps]} for turn in turns],
                "done": [plain(step) for step in done],
                "text": before_step(turns, done),
            }
            for turns, done in talks
        ],
        "lines": [{"line": line, "step": plain(read_step(first_line(line)))} for line in LINES],
        "plans": [{"tool": tool, "wait": wait, "plan": decide(tool, wait)} for tool, wait in CHANCES],
    }
    return json.dumps(examples, indent=2) + "\n"


if __name__ == "__main__":
    FILE.write_text(make())
