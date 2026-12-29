"""The tools of the support desk, and the line of text that uses one.

A model writes `> offer-refund: 49` on a line of its own when it wants to use a
tool. Several details have semicolons between them, because addresses are full
of commas.
"""

import difflib
import re
from dataclasses import dataclass

MARK = ">"

# What each tool does, which details it takes, and the options if there are only a few.
TOOLS: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "pull-up-account": ("open the customer's account", "full name or account ID", ()),
    "verify-identity": ("check who the customer is", "full name; account ID; order ID or zip code", ()),
    "validate-purchase": ("check that a purchase is real", "username; email; order ID", ()),
    "membership": ("note the membership level", "level", ("guest", "bronze", "silver", "gold")),
    "ask-the-oracle": ("ask the system whether something is allowed or true", "", ()),
    "subscription-status": ("look up the state of a subscription", "", ()),
    "shipping-status": (
        "note where a parcel is",
        "status",
        ("order received", "in transit", "out for delivery", "delivered"),
    ),
    "record-reason": (
        "write down a reason, a product or a way to pay",
        "reason",
        (
            "competitor",
            "yesterday",
            "email",
            "news",
            "spouse",
            "previous purchase",
            "promotional package",
            "subscription refund",
            "add value",
            "gift card",
            "paper check",
            "credit card",
        ),
    ),
    "enter-details": ("write down an address, an ID, a phone number or another detail", "detail", ("troubleshoot",)),
    "update-order": (
        "change an order",
        "change",
        (
            "change address",
            "change date",
            "change item",
            "change method",
            "change order",
            "change price",
            "change time",
            "give credit",
            "waive fee",
            "cancel shipment",
            "by mail",
            "in store",
            "drop off center",
        ),
    ),
    "update-account": (
        "change an account",
        "change",
        ("add service", "remove service", "extend subscription", "renew subscription"),
    ),
    "offer-refund": ("send money back", "amount in dollars", ()),
    "promo-code": ("make a new promo code", "", ()),
    "make-purchase": ("place an order for the customer", "product", ()),
    "make-password": ("make a new password", "", ()),
    "send-link": ("send the customer a link", "", ()),
    "notify-team": ("tell another team", "team", ("manager", "website team", "purchasing department")),
    "select-faq": ("open an answer in the help pages", "name of the answer", ()),
    "try-again": ("have the customer try once more", "", ()),
    "log-out-in": ("have the customer log out and in again", "", ()),
    "instructions": ("look for other things to try", "", ()),
}

# Clicks through the help pages. They lead to `select-faq`, but they decide nothing.
BROWSING = re.compile(r"search-\w+")


@dataclass(frozen=True)
class Step:
    """One thing that the staff do: they say something, or they use a tool."""

    text: str = ""
    tool: str = ""
    details: tuple[str, ...] = ()

    def __str__(self) -> str:
        if not self.tool:
            return self.text
        return f"{MARK} {self.tool}: {'; '.join(self.details)}" if self.details else f"{MARK} {self.tool}"


def read_step(line: str) -> Step:
    """Turns a line that a model wrote back into a step."""
    line = line.strip()
    if not line.startswith(MARK):
        return Step(text=line)
    name, _, rest = line[len(MARK) :].partition(":")
    details = tuple(tidy(detail) for detail in rest.split(";") if tidy(detail))
    return Step(tool=name.strip().lower(), details=details)


def tidy(detail: str, tool: str = "") -> str:
    """The same detail always looks the same. Typos in a known option get corrected."""
    detail = re.sub(r"\s+", " ", detail.lower().replace("$", " ")).strip(" .,;:!?\"'>")
    options = TOOLS[tool][2] if tool in TOOLS else ()
    close = difflib.get_close_matches(detail, options, n=1, cutoff=0.8)
    return close[0] if close else detail


def bare(detail: str) -> str:
    """Only the letters and digits. In an amount, the minus and the cents count as well."""
    amount = re.fullmatch(r"(-?\d+)(?:\.(\d*?)0*)?", detail.replace(",", ""))
    if not amount:
        return re.sub(r"[\s,.()\-]+", "", detail)
    dollars, cents = amount.groups()
    return f"{dollars}.{cents}" if cents else dollars


def is_same(a: Step, b: Step) -> bool:
    """True if both use the same tool with the same details.

    Commas, brackets and the order don't matter, and neither does a small typo
    in a name. In an option or a number every letter counts.
    """

    def details(step: Step) -> list[str]:
        plain = (bare(tidy(detail, step.tool)) for detail in step.details)
        return sorted(detail for detail in plain if detail not in ("", "n/a"))

    def is_alike(one: str, other: str) -> bool:
        if one == other:
            return True
        is_strict = any(letter.isdigit() for letter in one + other) or tidy(one, a.tool) in options
        return not is_strict and difflib.SequenceMatcher(None, one, other).ratio() > 0.9

    options = {bare(option) for option in TOOLS.get(a.tool, ("", "", ()))[2]}
    mine, yours = details(a), details(b)
    return a.tool == b.tool and len(mine) == len(yours) and all(map(is_alike, mine, yours))
