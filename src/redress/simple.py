"""What works without a language model. A trained model has to beat this, or it wasn't worth the trouble.

A classifier picks the tool from the words of the chat. The details come from
rules: options that somebody has said, and things that look like an ID, an
email address, an amount or a name.
"""

import re

from redress.chats import Chat
from redress.exam import Question, moments
from redress.tools import TOOLS, Step


def words_of(question: Question) -> tuple[str, str, str]:
    steps = [step for turn in question.turns for step in turn.steps] + question.done
    text = [step.tool.replace("-", "_") if step.tool else step.text.lower() for step in steps]
    used = [step.tool for step in steps if step.tool]
    end = "nothing" if not question.done else "tool" if steps[-1].tool else "question" if text[-1].endswith("?") else "statement"
    trail = [*(f"last_{k}_{tool}" for k, tool in enumerate(reversed(used[-3:]))), *used, f"used_{len(used)}"]
    return " ".join(text), " ".join(text[-3:]), " ".join([*trail, f"done_{min(len(question.done), 3)}", f"after_{end}"])


class Simple:
    def __init__(self, chats: list[Chat]):
        from scipy.sparse import hstack
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import SGDClassifier

        learned = moments(chats)
        rows = [words_of(moment.question) for moment in learned]
        self.readers = [
            TfidfVectorizer(ngram_range=(1, 2), min_df=3, sublinear_tf=True),
            TfidfVectorizer(ngram_range=(1, 2), min_df=3, sublinear_tf=True),
            TfidfVectorizer(token_pattern=r"\S+", ngram_range=(1, 2), min_df=2),
        ]
        table = hstack([reader.fit_transform([row[k] for row in rows]) for k, reader in enumerate(self.readers)]).tocsr()
        kinds = [moment.kind for moment in learned]
        self.when = SGDClassifier(loss="log_loss", alpha=2e-6, max_iter=12, random_state=0).fit(table, kinds)
        due = [k for k, kind in enumerate(kinds) if kind == "tool"]
        self.which = SGDClassifier(loss="log_loss", alpha=2e-6, max_iter=12, random_state=0)
        self.which.fit(table[due], [learned[k].step.tool for k in due])

    def table(self, questions: list[Question]):
        from scipy.sparse import hstack

        rows = [words_of(question) for question in questions]
        return hstack([reader.transform([row[k] for row in rows]) for k, reader in enumerate(self.readers)]).tocsr()

    def use_tool(self, questions: list[Question]) -> list[Step]:
        tools = self.which.predict(self.table(questions))
        return [Step(tool=str(tool), details=look_up(tool, question)) for tool, question in zip(tools, questions, strict=True)]

    def plan(self, questions: list[Question]) -> list[str]:
        return [str(kind) for kind in self.when.predict(self.table(questions))]


def last(found: list[str]) -> list[str]:
    return found[-1:] or ["n/a"]


def look_up(tool: str, question: Question) -> tuple[str, ...]:
    said = [step.text.lower() for turn in question.turns if turn.who == "customer" for step in turn.steps]
    text = " \n ".join(said)
    email = re.findall(r"[\w.]+@[\w.]+\w", text)
    order = re.findall(r"\b\d{10}\b", text)
    account = [it for it in re.findall(r"\b(?=[a-z]*\d)(?=\d*[a-z])[a-z0-9]{8,12}\b", text) if f"{it}@" not in text]
    username = [it.split("@")[0] for it in email]
    names = re.findall(r"\b([a-z]+ [a-z]+)\b", " \n ".join(line for line in said if len(line.split()) in (2, 3, 4)))
    amount = re.findall(r"\$\s?(\d+(?:\.\d\d)?)", text)
    options = [option for option in TOOLS[tool][2] if option in text]
    match tool:
        case "pull-up-account":
            return tuple(names[:1] or last(account))
        case "verify-identity":
            return (*(names[:1] or ["n/a"]), *last(account), *last(order))
        case "validate-purchase":
            return (*last(username), *last(email), *last(order))
        case "offer-refund":
            return tuple(last(amount))
        case "enter-details":
            return tuple(re.findall(r"\d+ [a-z]+ (?:st|ave|dr|rd|lane)\b.*\d{5}", text)[-1:] or last(username or account))
    return tuple(options[-1:]) if TOOLS[tool][2] else ()
