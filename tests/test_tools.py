import pytest

from redress.tools import TOOLS, Step, is_same, read_step


@pytest.mark.parametrize(
    ("line", "step"),
    [
        ("> offer-refund: 49", Step(tool="offer-refund", details=("49",))),
        (">offer-refund: $49.", Step(tool="offer-refund", details=("49",))),
        ("> verify-identity: Ada Obi; x1; ", Step(tool="verify-identity", details=("ada obi", "x1"))),
        ("> promo-code", Step(tool="promo-code")),
        ("> promo-code:", Step(tool="promo-code")),
        ("I can offer you a refund: $49", Step(text="I can offer you a refund: $49")),
        (">", Step()),
    ],
)
def test_reads_what_a_model_wrote(line, step):
    assert read_step(line) == step


def test_a_step_survives_the_way_into_text_and_back():
    for tool, (_, _, options) in TOOLS.items():
        step = Step(tool=tool, details=options[:1])
        assert read_step(str(step)) == step


def test_spaces_and_commas_make_no_difference():
    a = Step(tool="enter-details", details=("1 Main St, Lagos, NY 10001",))
    assert is_same(a, Step(tool="enter-details", details=("1 main st lagos ny 10001",)))
    assert not is_same(a, Step(tool="enter-details", details=("2 main st lagos ny 10001",)))


def test_a_typo_in_an_option_is_no_mistake():
    assert is_same(Step(tool="membership", details=("silver",)), Step(tool="membership", details=("sliver",)))
    assert not is_same(Step(tool="membership", details=("silver",)), Step(tool="membership", details=("gold",)))


def test_the_order_and_the_number_of_details_matter():
    a = Step(tool="verify-identity", details=("ada obi", "x1", "99"))
    assert not is_same(a, Step(tool="verify-identity", details=("ada obi", "99", "x1")))
    assert not is_same(a, Step(tool="verify-identity", details=("ada obi", "x1")))
