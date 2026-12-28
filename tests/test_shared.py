import shared


def test_the_examples_for_the_website_are_fresh():
    assert shared.make() == shared.FILE.read_text(), "run: uv run python tests/shared.py"
