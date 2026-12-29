"""Models in the format of llama.cpp. It runs them on ordinary computers, and in the browser."""

import hashlib
import json
import math
import socket
import subprocess
import sys
import tarfile
import time
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from redress.chats import Chat, Turn, download
from redress.exam import Question
from redress.model import END, SYSTEM, before_step, decide, first_line, heading
from redress.tools import MARK, Step, read_step

LLAMA = "b13550"
LLAMA_COMMIT = "60623daf329e0ff7e0071527b31086a345944f6c"
LLAMA_SHA256 = "b88a1c050a9042481531dbbe1f466814eb867b001f6521d393cc671c919fbb2d"
CODE = "https://github.com/ggml-org/llama.cpp"
TOOLS = Path("tools")
# The real staff rarely do more before they wait for an answer.
MOST_STEPS = 7


def programs() -> Path:
    """Downloads the programs that shrink and run a model."""
    folder = TOOLS / LLAMA
    if not folder.exists():
        TOOLS.mkdir(exist_ok=True)
        packed = TOOLS / "llama.tar.gz"
        packed.write_bytes(download(f"{CODE}/releases/download/{LLAMA}/llama-{LLAMA}-bin-ubuntu-x64.tar.gz"))
        if hashlib.sha256(packed.read_bytes()).hexdigest() != LLAMA_SHA256:
            raise ValueError("The programs of llama.cpp aren't the ones that this project was made with.")
        with tarfile.open(packed) as archive:
            archive.extractall(folder, filter="data")
    return next(folder.rglob("llama-quantize")).parent


def shrink(model: Path, out: Path, kinds: list[str]) -> dict[str, Path]:
    """Writes the model into one file for each kind. "F16" is the full size, "Q8_0" about half and "Q4_K_M" about a third."""
    code = TOOLS / "llama.cpp"
    if not code.exists():
        TOOLS.mkdir(exist_ok=True)
        subprocess.run(["git", "clone", "-q", "--depth", "1", "--branch", LLAMA, CODE, str(code)], check=True)
    head = subprocess.run(["git", "-C", str(code), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout
    if head.strip() != LLAMA_COMMIT:
        raise ValueError(f"The code of llama.cpp in {code} isn't the one that this project was made with.")
    out.mkdir(parents=True, exist_ok=True)
    full = out / "f16.gguf"
    subprocess.run(
        [sys.executable, str(code / "convert_hf_to_gguf.py"), str(model), "--outfile", str(full), "--outtype", "f16"], check=True
    )
    files = {"F16": full}
    for kind in kinds:
        files[kind] = out / f"{kind.lower()}.gguf"
        subprocess.run([str(programs() / "llama-quantize"), str(full), str(files[kind]), kind], check=True)
    return files


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class Packed:
    """Takes the first two parts of the exam.

    `system` gives the instructions for a case. `lead` comes before every answer:
    some models think aloud unless they find an empty thought there.
    """

    def __init__(self, file: Path, system: Callable[[str], str] = lambda case: SYSTEM, lead: str = "", together: int = 4):
        self.system, self.lead, self.together = system, lead, together
        # A port of its own, or the server of another model could answer the questions.
        self.port = free_port()
        command = [programs() / "llama-server", "-m", file, "--port", self.port, "-c", 4096 * together, "-np", together]
        # It would also keep the chats that are finished, and a big model then fills the whole memory.
        command += ["--cache-ram", 0]
        self.server = subprocess.Popen([str(part) for part in command], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            self.wait()
            (self.mark,) = self.ask("tokenize", content=MARK)["tokens"]
            (self.end,) = self.ask("tokenize", content=END)["tokens"]
        except BaseException:
            self.close()
            raise

    def wait(self) -> None:
        """Until the server has loaded the model."""
        for _ in range(300):
            time.sleep(1)
            if self.server.poll() is not None:
                raise RuntimeError("llama.cpp stopped before it was ready. Is the file of the model there?")
            try:
                if self.ask("health")["status"] == "ok":
                    return
            except OSError:
                continue
        raise TimeoutError("llama.cpp didn't start.")

    def __enter__(self) -> "Packed":
        return self

    def __exit__(self, *_) -> None:
        self.close()

    def close(self) -> None:
        self.server.terminate()
        self.server.wait()

    def ask(self, what: str, **question) -> dict:
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/{what}",
            json.dumps(question).encode() if question else None,
            {"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=900) as answer:
            return json.load(answer)

    def reads_like(self, encode: Callable[[str], list[int]], chats: list[Chat]) -> bool:
        """True if llama.cpp cuts the chats into the same tokens as the program that trained the model."""
        texts = [before_step(chat.turns, []) for chat in chats]
        return all(self.ask("tokenize", content=text, add_special=True)["tokens"] == encode(text) for text in texts)

    def each(self, do: Callable, questions: list[Question]) -> list:
        """Goes through several chats at a time.

        Every chat stays with one reader and keeps its order, because llama.cpp
        remembers what each reader has read last, and only reads what is new.
        """
        chats: dict[int, list[int]] = {}
        for place, question in enumerate(questions):
            chats.setdefault(question.chat, []).append(place)
        answers: list = [None] * len(questions)

        def read(slot: int) -> None:
            for places in list(chats.values())[slot :: self.together]:
                for place in places:
                    it = questions[place]
                    text = before_step(it.turns, it.done, self.system(it.case), self.lead)
                    answers[place] = do(text, id_slot=slot)

        with ThreadPoolExecutor(self.together) as pool:
            list(pool.map(read, range(self.together)))
        return answers

    def use_tool(self, questions: list[Question]) -> list[Step]:
        # The tool is due, so the mark at the start of the line is a given.
        def write(text: str, **options) -> Step:
            answer = self.ask("completion", prompt=text + MARK, n_predict=48, temperature=0, stop=["\n", END], **options)
            return read_step(MARK + first_line(answer["content"]))

        return self.each(write, questions)

    def look(self, text: str, **options) -> tuple[float, float, str]:
        """The chance of a tool, the chance that the turn ends, and the most likely word to start a reply with."""
        answer = self.ask("completion", prompt=text, n_predict=1, n_probs=50, temperature=0, **options)
        top = answer["completion_probabilities"][0]["top_logprobs"]
        chances = {it["id"]: math.exp(it["logprob"]) for it in top}
        words = [it["token"] for it in top if it["id"] not in (self.mark, self.end)]
        return chances.get(self.mark, 0), chances.get(self.end, 0), words[0]

    def next(self, text: str, **options) -> tuple[str, str]:
        """What to do next, and the word to start a reply with."""
        is_first = text.endswith(heading("staff") + self.lead)
        # A turn ends right after its last word. Once there is a line break, another step has to follow.
        if not is_first and self.look(text.removesuffix("\n"), **options)[1] >= 0.5:
            return "wait", ""
        tool, wait, word = self.look(text, **options)
        return decide(tool, wait), word

    def plan(self, questions: list[Question]) -> list[str]:
        return self.each(lambda text, **options: self.next(text, **options)[0], questions)

    def answer(self, case: str, turns: list[Turn]) -> list[Step]:
        """Takes one step after the other, until it wants to wait for the customer. The website does the same."""
        done: list[Step] = []
        while len(done) < MOST_STEPS:
            text = before_step(turns, done, self.system(case), self.lead)
            plan, word = self.next(text)
            if plan == "wait" and done:
                break
            start = MARK if plan == "tool" else word
            rest = self.ask("completion", prompt=text + start, n_predict=90, temperature=0, stop=["\n", END])["content"]
            step = read_step(first_line(start + rest))
            if not str(step).strip(f"{MARK} ") or step in done:
                break
            done.append(step)
        return done
