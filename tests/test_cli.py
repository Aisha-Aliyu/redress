import json
from argparse import Namespace
from dataclasses import astuple

import pytest

from redress.cli import report
from redress.exam import Answer


@pytest.fixture
def hand_in(tmp_path):
    """Writes down the answers of one computer."""

    def write(name: str, share: int, shares: int, *calls: str) -> None:
        answers = [astuple(Answer(share, "tool", "tool", "> offer-refund: 49", call)) for call in calls]
        # Without anything else, there would be no share of needless tools.
        answers.append(astuple(Answer(share, "wait", "wait")))
        part = {"who": name, "share": share, "shares": shares, "minutes": 1.5, "answers": answers}
        (tmp_path / f"{name}-{share}.json").write_text(json.dumps(part))

    return write


def test_the_answers_of_all_computers_become_one_report(tmp_path, hand_in):
    hand_in("small", 0, 2, "> offer-refund: 49")
    hand_in("small", 1, 2, "> offer-refund: 94")
    report(Namespace(answers=tmp_path, out=tmp_path / "out"))
    result = json.loads((tmp_path / "out/small.json").read_text())
    assert (result["who"], result["chats"], result["minutes"]) == ("small", 2, 3.0)
    assert result["exam"]["exact"]["right"] == 0.5


def test_a_part_of_the_answers_gets_no_grade(tmp_path, hand_in):
    hand_in("small", 0, 2, "> offer-refund: 49")
    hand_in("big", 0, 1, "> offer-refund: 49")
    with pytest.raises(SystemExit, match="for small"):
        report(Namespace(answers=tmp_path, out=tmp_path / "out"))
    assert [path.name for path in (tmp_path / "out").iterdir()] == ["big.json"]
