"""The support chats: where they come from, and how they get ready for a model.

They are from the Action-Based Conversations Dataset by ASAPP Research (MIT
license): 10,000 chats between two people, one of whom played the customer and
the other one the staff, who had a handbook to follow.
"""

import gzip
import hashlib
import json
import os
import random
import re
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from redress.tools import BROWSING, TOOLS, Step, tidy

SOURCE = "https://raw.githubusercontent.com/asappresearch/abcd/6b8700ce67c6b37b062dd7a60abc76d7ef832a97/data/"
FILES = {
    "abcd_v1.1.json.gz": "2bdf53ac359543dcdc38d55bc6513e78df120363f8f44870716e909f4606de15",
    "guidelines.json": "9264557941df24fe075138a632a2345172971573124a354ccb2ceee2a12e4c2a",
}
FOLDER = Path(os.environ.get("REDRESS_DATA", "data"))

# A few people forgot that they were playing, and a few were rude.
UNFIT = re.compile(r"\b(m?turk(er|ers)?|requester|this hit|fuck\w*|shit\w*|bitch\w*|wtf)\b", re.IGNORECASE)
SHOP = re.compile(r"\b(https?://)?(www\.)?_?acme\w*(\s*-?\s*(brands?|corp\w*|co|inc)\b)?(\.com(/[\w/-]*)?)?", re.IGNORECASE)

# Things that only the shop's computer can know. A model leaves a gap for them, so it can't make them up.
GAPS = {
    "{code}": ("promo-code", re.compile(r"\b(?=[A-Z]*\d)[A-Z0-9]{4,7}\b|\b(?!REDRESS|THANK|SORRY|HELLO|GREAT)[A-Z]{5}\b")),
    "{password}": ("make-password", re.compile(r"\b(?=[a-z]*\d)(?=\d*[a-z])[a-z0-9]{8,13}\b")),
    "{username}": ("verify-identity", re.compile(r"(?<=\bis )[a-z]+\d+\b|(?<=\bis: )[a-z]+\d+\b")),
}


@dataclass
class Turn:
    """Everything that one side does until the other side answers."""

    who: str
    steps: list[Step]

    def __str__(self) -> str:
        return "\n".join(str(step) for step in self.steps)


@dataclass
class Chat:
    id: int
    # What the customer wants, like "return_size". It is also the name of a page in the handbook.
    case: str
    turns: list[Turn]


def fetch(name: str) -> bytes:
    """Reads a file of the dataset, and downloads it the first time."""
    path = FOLDER / name
    if not path.exists():
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(download(SOURCE + name))
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != FILES[name]:
        path.unlink()
        raise ValueError(f"{name} isn't the file that this project was made with. Please try again.")
    return content


def download(address: str) -> bytes:
    """When twenty computers ask at once, the server turns some of them away. Those wait and ask again."""
    for pause in (5, 15, 45):
        try:
            with urllib.request.urlopen(address, timeout=120) as answer:
                return answer.read()
        except OSError as error:
            print(f"{address}: {error}. Next try in {pause} seconds.", flush=True)
            time.sleep(pause)
    with urllib.request.urlopen(address, timeout=120) as answer:
        return answer.read()


def load(split: str, renamed: float = 0.0, seed: int = 0) -> list[Chat]:
    """Loads the "train", "dev" or "test" chats.

    All chats together have only ten customers. With `renamed`, that share of
    them gets a new name, so a model has to copy names instead of knowing them.
    The names in the training chats never come back in the other two.
    """
    source = json.loads(gzip.decompress(fetch("abcd_v1.1.json.gz")))[split]
    chance = random.Random(seed)
    chats = []
    for raw in source:
        if any(UNFIT.search(text) for _, text in raw["original"]):
            continue
        swap = rename(raw["scenario"]["personal"], chance, split == "train") if chance.random() < renamed else str
        chats.append(read_chat(raw, swap))
    return [chat for chat in chats if any(turn.who == "staff" for turn in chat.turns)]


def read_chat(raw: dict, swap=str) -> Chat:
    turns: list[Turn] = []
    used: set[str] = set()
    for (who, text), marks in zip(raw["original"], raw["delexed"], strict=True):
        tool, details = marks["targets"][2:4]
        if who == "action" and (tool not in TOOLS or BROWSING.fullmatch(tool)):
            continue
        if who == "action":
            step = Step(tool=tool, details=tuple(filter(None, (tidy(clean(swap(it)), tool) for it in details))))
            used.add(tool)
        else:
            text = clean(swap(text))
            step = Step(text=leave_gaps(text, used) if who == "agent" else text)
        side = "customer" if who == "customer" else "staff"
        if step == Step():
            continue
        if turns and turns[-1].who == side:
            # Somebody clicked twice.
            if step.tool and step in turns[-1].steps[-1:]:
                continue
            turns[-1].steps.append(step)
        else:
            turns.append(Turn(side, [step]))
    return Chat(raw["convo_id"], raw["scenario"]["subflow"], turns)


def clean(text: str) -> str:
    text = text.translate(str.maketrans({"\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"', "\xb4": "'", "\xa0": " "}))
    text = SHOP.sub("Redress", re.sub("([a-z])(Acme)", r"\1 \2", text))
    return re.sub(r"\s+", " ", text).strip().rstrip(">]\\").lstrip(">").strip()


def leave_gaps(text: str, used: set[str]) -> str:
    for gap, (tool, pattern) in GAPS.items():
        if tool in used:
            text = pattern.sub(gap, text)
    return text


FIRST_NAMES = """aaliyah abebe adaeze ahmed aisha akira alejandro amara amina ana andile anika antonio arjun astrid ayodele
beatriz bilal boris camila carlos chen chiamaka chidi chinedu clara dalia daniel diego efua elena elif emeka emma ephraim
esther fatima felix femi fiona folake george grace hana hannah hassan helena hiro ibrahim ifeoma imani ingrid isaac isabel
ivan jamal jana jin jonas julia kamal karim kofi kwame lars laura leila lena lin lucas lucia maria mateo maya mei mia
michael mohammed musa nadia naomi ngozi nia nikhil noah nora obinna olga oliver omar oscar patience paul pedro peter priya
rachel rahul ravi rosa ruth sadiq samuel sara sean seun sofia stella sven tariq thabo theo tomas tunde uche umar valentina
victor wei william yara yusuf zainab zara zoe""".split()
LAST_NAMES = """abdullahi abubakar adebayo adeyemi ali anderson andersson baker bello bianchi brown castro chan cohen costa
danjuma diaz diallo dogan dubois eze fernandez fischer garcia georgiou gomez green gupta haddad hansen hernandez hill
horvat hussain ibrahim iyer jackson jansen johnson jones kaya khan kim kimani kovac kowalski kumar larsen lee lopez
martin mbeki mehta mensah miller mohamed moreau moyo murphy mutua nakamura nguyen novak nwosu obi okafor okeke okonkwo
olsen osei owusu park patel pereira petrov popescu rahman ramirez reid rossi ruiz sato schmidt sharma silva singh smith
sokolov suleiman tanaka taylor torres usman vargas virtanen walker weber white wilson wong yamamoto yilmaz young yusuf
zhou zulu""".split()


def rename(person: dict, chance: random.Random, is_training: bool):
    """Gives a customer another name, also inside the user name and the email address."""
    old_first, old_last = person["customer_name"].lower().split()
    first, last = (
        chance.choice([name for k, name in enumerate(names) if (k % 5 > 0) == is_training]) for names in (FIRST_NAMES, LAST_NAMES)
    )
    handles = {}
    for handle in {person.get("username", ""), person.get("email", "").split("@")[0]} - {""}:
        for start, new in (
            (old_first + old_last, first + last),
            (old_first[0] + old_last, first[0] + last),
            (old_first + old_last[0], first + last[0]),
            (old_first[0] + old_last[0], first[0] + last[0]),
        ):
            if handle.lower().startswith(start):
                handles[handle.lower()] = new + handle.lower()[len(start) :]
                break
    names = {**handles, old_first: first, old_last: last}
    words = re.compile(r"(?<![a-z])(" + "|".join(map(re.escape, sorted(names, key=len, reverse=True))) + r")(?![a-z])", re.I)

    def swap(text: str) -> str:
        def new(match: re.Match) -> str:
            old = match.group()
            name = names[old.lower()]
            return name.title() if old.istitle() else name.upper() if old.isupper() and len(old) > 2 else name

        return words.sub(new, text)

    return swap


def handbook() -> dict[str, str]:
    """The pages of the handbook, by the case that they are for."""
    cases = {
        "Account Access": "recover_username recover_password reset_2fa",
        "Manage Account": "status_service_added status_service_removed status_shipping_question status_credit_missing "
        "manage_change_address manage_change_name manage_change_phone manage_payment_method",
        "Order Issue": "status_mystery_fee status_delivery_time status_payment_method status_quantity "
        "manage_upgrade manage_downgrade manage_create manage_cancel",
        "Product Defect": "refund_initiate refund_update refund_status return_stain return_color return_size",
        "Purchase Dispute": "bad_price_competitor bad_price_yesterday out_of_stock_general out_of_stock_one_item "
        "promo_code_invalid promo_code_out_of_date mistimed_billing_already_returned mistimed_billing_never_bought",
        "Shipping Issue": "status manage missing cost",
        "Single-Item Query": "boots shirt jeans jacket",
        "Storewide Query": "pricing membership timing policy",
        "Subscription Inquiry": "status_active status_due_amount status_due_date manage_pay_bill manage_extension manage_dispute_bill",
        "Troubleshoot Site": "credit_card shopping_cart search_results slow_speed",
    }
    book = json.loads(fetch("guidelines.json"))
    pages = {}
    for chapter, names in cases.items():
        for name, (title, page) in zip(names.split(), book[chapter]["subflows"].items(), strict=True):
            lines = [f"{chapter}: {title}"]
            for action in page["actions"]:
                lines.append(f"- {action['button']}: {action['text']}".rstrip(": "))
                lines += [f"  - {line}" for line in action["subtext"]]
            lines += [f"- {line}" for line in page.get("instructions", [])]
            pages[name] = clean_page("\n".join(lines))
    return pages


def page_for(case: str, pages: dict[str, str]) -> str:
    """The page that the staff had to follow. Questions have a longer name than their page, like "shirt_how_4"."""
    fitting = [name for name in pages if f"{case}_".startswith(f"{name}_")]
    return pages[max(fitting, key=len)]


def clean_page(text: str) -> str:
    return re.sub(r"[ \t]+", " ", SHOP.sub("Redress", text)).replace("\n ", "\n  ").strip()
