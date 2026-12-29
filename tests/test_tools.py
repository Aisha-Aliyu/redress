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


def test_an_amount_has_to_be_exact():
    def refund(amount: str) -> Step:
        return Step(tool="offer-refund", details=(amount,))

    for same in ("49", "$49", "49.00", "49.0"):
        assert is_same(refund("49"), refund(same)), same
    for other in ("4.9", "-49", "49.50", "490", "0.49"):
        assert not is_same(refund("49"), refund(other)), other
    assert is_same(refund("1,049.5"), refund("1049.50"))
    # A phone number isn't an amount.
    phone = Step(tool="enter-details", details=("(977) 625-2661",))
    assert is_same(phone, Step(tool="enter-details", details=("977-625-2661",)))


def test_a_typo_in_an_option_is_no_mistake():
    assert is_same(Step(tool="membership", details=("silver",)), Step(tool="membership", details=("sliver",)))
    assert not is_same(Step(tool="membership", details=("silver",)), Step(tool="membership", details=("gold",)))


def test_the_order_of_the_details_makes_no_difference_but_their_number_does():
    a = Step(tool="verify-identity", details=("ada obi", "x1", "99"))
    assert is_same(a, Step(tool="verify-identity", details=("ada obi", "99", "x1")))
    assert is_same(a, Step(tool="verify-identity", details=("n/a", "ada obi", "99", "x1")))
    assert not is_same(a, Step(tool="verify-identity", details=("ada obi", "x1")))
    assert not is_same(a, Step(tool="verify-identity", details=("ada obi", "x1", "98")))


def test_a_typo_is_fine_in_a_name_but_not_in_a_number_or_an_option():
    def order(product: str) -> Step:
        return Step(tool="make-purchase", details=(product,))

    assert is_same(order("tommy hilfinger shirt"), order("tommy hilfiger shirt"))
    assert not is_same(order("tommy hilfiger shirt"), order("tommy hilfiger jacket"))
    assert not is_same(order("aobi12345678"), order("aobi12345679"))
    assert not is_same(Step(tool="update-order", details=("change date",)), Step(tool="update-order", details=("change time",)))
