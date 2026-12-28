"""Language models that take the exam: a trained one, or one that only gets instructions."""

import random
from collections.abc import Callable, Iterator
from pathlib import Path

import torch

from redress.chats import Chat, handbook, page_for
from redress.exam import Choice, Moment
from redress.model import END, SYSTEM, before_step, decide, first_line
from redress.tools import MARK, TOOLS, Step, read_step

# What a model without training gets to read.
PROMPT = (Path(__file__).parent / "prompt.txt").read_text().rstrip()


class Student:
    """A model from Hugging Face.

    `system` gives the instructions for a chat. `lead` comes before every answer:
    some models think aloud unless they find an empty thought there.
    """

    def __init__(self, model, tokenizer, system: Callable[[Chat], str] = lambda chat: SYSTEM, lead: str = "", batch: int = 24_000):
        self.model, self.tokenizer, self.system, self.lead, self.batch = model, tokenizer, system, lead, batch
        self.end = tokenizer.convert_tokens_to_ids(END)

    def before(self, moment: Moment) -> str:
        return before_step(moment.turns, moment.done, self.system(moment.chat), self.lead)

    def tokens(self, text: str) -> list[int]:
        return self.tokenizer.encode(text, add_special_tokens=False)

    def use_tool(self, moments: list[Moment]) -> list[Step]:
        # The tool is due, so the mark at the start of the line is a given.
        lines = self.write([self.before(moment) + MARK for moment in moments], 48)
        return [read_step(MARK + first_line(line)) for line in lines]

    def table(self, rows: list[list[int]], side: str) -> tuple[torch.Tensor, torch.Tensor]:
        """Puts lists of tokens into one table, with gaps on one side, and a second one that says where the gaps are."""
        longest = max(map(len, rows))
        table = torch.zeros(len(rows), longest, dtype=torch.long)
        mask = torch.zeros(len(rows), longest, dtype=torch.long)
        for k, row in enumerate(rows):
            place = slice(longest - len(row), longest) if side == "left" else slice(len(row))
            table[k, place], mask[k, place] = torch.tensor(row), 1
        return table.to(self.model.device), mask.to(self.model.device)

    def groups(self, texts: list[str], extra: int = 0) -> Iterator[tuple[list[int], list[list[int]]]]:
        """Texts of about the same length, as many as fit into the memory. Long ones come first."""
        rows = [self.tokens(text) for text in texts]
        order = sorted(range(len(rows)), key=lambda k: -len(rows[k]))
        while order:
            size = max(1, self.batch // (len(rows[order[0]]) + extra))
            now, order = order[:size], order[size:]
            yield now, [rows[k] for k in now]

    @torch.no_grad()
    def write(self, texts: list[str], tokens: int) -> list[str]:
        """Continues each text with the most likely words, up to the end of the line."""
        written = [""] * len(texts)
        stops = [self.end, *self.tokens("\n")]
        for places, rows in self.groups(texts, tokens):
            table, mask = self.table(rows, "left")
            found = self.model.generate(
                input_ids=table,
                attention_mask=mask,
                max_new_tokens=tokens,
                do_sample=False,
                temperature=None,
                top_p=None,
                top_k=None,
                repetition_penalty=1.0,
                eos_token_id=stops,
                pad_token_id=self.end,
            )
            for place, row in zip(places, found[:, table.shape[1] :], strict=True):
                written[place] = self.tokenizer.decode(row, skip_special_tokens=False)
        return written

    @torch.no_grad()
    def plan(self, moments: list[Moment]) -> list[str]:
        plans = [""] * len(moments)
        (mark,) = self.tokens(MARK)
        for places, rows in self.groups([self.before(moment) for moment in moments]):
            table, mask = self.table(rows, "left")
            spots = (mask.cumsum(-1) - 1).clamp(min=0)
            logits = self.model(input_ids=table, attention_mask=mask, position_ids=spots, logits_to_keep=1).logits[:, -1]
            for place, chances in zip(places, logits.float().softmax(-1), strict=True):
                plans[place] = decide(float(chances[mark]), float(chances[self.end]))
        return plans

    @torch.no_grad()
    def pick(self, choices: list[Choice]) -> list[int]:
        """Takes the reply whose words are the most likely ones on average."""
        picked = []
        for choice in choices:
            start = torch.tensor([self.tokens(self.before(choice.moment))], device=self.model.device)
            table, mask = self.table([self.tokens(reply) for reply in choice.replies], "right")
            # All replies have the same chat before them, so the model reads it once.
            first = self.model(input_ids=start, use_cache=True, logits_to_keep=1)
            cache = first.cache
            cache.batch_repeat_interleave(len(table))
            rest = self.model(
                input_ids=table[:, :-1],
                attention_mask=torch.cat([torch.ones(len(table), start.shape[1], device=mask.device, dtype=torch.long), mask[:, :-1]], 1),
                cache=cache,
            )
            logits = torch.cat([first.logits.expand(len(table), -1, -1), rest.logits], 1).float()
            chances = logits.log_softmax(-1).gather(-1, table[..., None])[..., 0]
            picked.append(int(((chances * mask).sum(1) / mask.sum(1)).argmax()))
        return picked


def instructions(examples: list[Chat], seed: int = 0) -> Callable[[Chat], str]:
    """The best that a prompt can do: all tools, the right page of the handbook, and a whole chat about the same case."""
    pages, chance = handbook(), random.Random(seed)
    alike: dict[str, list[Chat]] = {}
    for chat in examples:
        alike.setdefault(chat.case, []).append(chat)
    # A chat that shows as many steps of the page as possible, and isn't too long.
    models = {case: max(chance.sample(some, min(12, len(some))), key=value) for case, some in alike.items()}

    def write(chat: Chat) -> str:
        shown = models.get(chat.case) or models[min(models)]
        example = "\n".join(f"{'Customer' if turn.who == 'customer' else 'You'}:\n{turn}" for turn in shown.turns)
        return PROMPT.format(mark=MARK, tools=tool_list(), page=page_for(chat.case, pages), example=example)

    return write


def value(chat: Chat) -> float:
    steps = [step for turn in chat.turns if turn.who == "staff" for step in turn.steps]
    return len({step.tool for step in steps if step.tool}) - len(str(chat.turns)) / 4000


def tool_list() -> str:
    lines = []
    for name, (purpose, details, options) in TOOLS.items():
        line = f"{MARK} {name}: {details}" if details else f"{MARK} {name}"
        line += f"   ({purpose}"
        line += f"; options: {', '.join(options)})" if options else ")"
        lines.append(line)
    return "\n".join(lines)
