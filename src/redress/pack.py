"""Makes a trained model small enough for a browser. The small version has to take the exam as well."""

import hashlib
import json
import math
import subprocess
import sys
import tarfile
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from redress.chats import Chat
from redress.exam import Choice, Moment
from redress.model import END, before_step, decide, first_line
from redress.tools import MARK, Step, read_step

LLAMA = "b13550"
LLAMA_SHA256 = "b88a1c050a9042481531dbbe1f466814eb867b001f6521d393cc671c919fbb2d"
CODE = "https://github.com/ggml-org/llama.cpp"
PORT = 8099


def get_llama(folder: Path) -> tuple[Path, Path]:
    """Downloads the script that converts a model, and the programs that shrink and run it."""
    code, programs = folder / "llama.cpp", folder / "programs"
    folder.mkdir(parents=True, exist_ok=True)
    if not code.exists():
        subprocess.run(["git", "clone", "-q", "--depth", "1", "--branch", LLAMA, CODE, str(code)], check=True)
    if not programs.exists():
        packed = folder / "llama.tar.gz"
        urllib.request.urlretrieve(f"{CODE}/releases/download/{LLAMA}/llama-{LLAMA}-bin-ubuntu-x64.tar.gz", packed)
        if hashlib.sha256(packed.read_bytes()).hexdigest() != LLAMA_SHA256:
            raise ValueError("The programs of llama.cpp aren't the ones that this project was made with.")
        with tarfile.open(packed) as archive:
            archive.extractall(programs, filter="data")
    return code / "convert_hf_to_gguf.py", next(programs.rglob("llama-quantize")).parent


def pack(model: Path, kinds: list[str], out: Path, tools: Path) -> dict[str, Path]:
    """Writes the model into one file for each kind, like "Q8_0" or "Q4_K_M"."""
    convert, programs = get_llama(tools)
    full = out / f"{model.name}-f16.gguf"
    subprocess.run([sys.executable, str(convert), str(model), "--outfile", str(full), "--outtype", "f16"], check=True)
    files = {}
    for kind in kinds:
        files[kind] = out / f"{model.name}-{kind.lower()}.gguf"
        subprocess.run([str(programs / "llama-quantize"), str(full), str(files[kind]), kind], check=True)
    full.unlink()
    return files


class Packed:
    """Takes the exam with llama.cpp, whose code also runs the model in the browser."""

    def __init__(self, file: Path, tools: Path, together: int = 4):
        _, programs = get_llama(tools)
        self.together = together
        command = [programs / "llama-server", "-m", file, "--port", PORT, "-c", 2048 * together, "-np", together]
        self.server = subprocess.Popen([str(part) for part in command], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(120):
            time.sleep(1)
            try:
                if self.ask("health")["status"] == "ok":
                    break
            except OSError:
                continue
        else:
            self.close()
            raise TimeoutError("llama.cpp didn't start.")
        (self.mark,) = self.ask("tokenize", content=MARK)["tokens"]
        (self.end,) = self.ask("tokenize", content=END)["tokens"]

    def close(self) -> None:
        self.server.terminate()
        self.server.wait()

    def ask(self, what: str, **question) -> dict:
        request = urllib.request.Request(
            f"http://127.0.0.1:{PORT}/{what}",
            json.dumps(question).encode() if question else None,
            {"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=300) as answer:
            return json.load(answer)

    def check_tokens(self, tokenizer, chats: list[Chat]) -> None:
        """Both programs have to cut a text into the same tokens."""
        for chat in chats:
            text = before_step(chat.turns, [])
            if self.ask("tokenize", content=text, add_special=True)["tokens"] != tokenizer.encode(text, add_special_tokens=False):
                raise ValueError(f"llama.cpp reads chat {chat.id} in another way.")

    def each(self, work, moments: list[Moment]) -> list:
        with ThreadPoolExecutor(self.together) as pool:
            return list(pool.map(lambda moment: work(before_step(moment.turns, moment.done)), moments))

    def use_tool(self, moments: list[Moment]) -> list[Step]:
        def write(text: str) -> Step:
            answer = self.ask("completion", prompt=text + MARK, n_predict=48, temperature=0, stop=["\n", END])
            return read_step(MARK + first_line(answer["content"]))

        return self.each(write, moments)

    def plan(self, moments: list[Moment]) -> list[str]:
        def think(text: str) -> str:
            answer = self.ask("completion", prompt=text, n_predict=1, temperature=0, n_probs=50)
            top = answer["completion_probabilities"][0]["top_logprobs"]
            chances = {it["id"]: math.exp(it["logprob"]) for it in top}
            return decide(chances.get(self.mark, 0), chances.get(self.end, 0))

        return self.each(think, moments)

    def pick(self, choices: list[Choice]) -> None:
        return None
