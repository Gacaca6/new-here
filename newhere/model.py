"""Talk to a free model through the Sprites OpenRouter connector. The key never reaches this computer."""

from __future__ import annotations

import datetime
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

MODELS = [  # best first; a busy one refuses at once and the next is asked
    "nvidia/nemotron-3.5-super-vl:free", "z-ai/glm-5.3:free", "prime-intellect/intellect-4:free",
    "nvidia/nemotron-3.5-lightning:free", "google/gemma-4-31b-it:free", "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
]
PATIENCE = 40  # seconds for one answer
A_DAY = 48  # OpenRouter allows 50 free requests a day


class OutOfCalls(RuntimeError):
    pass


class Model:
    def __init__(self, base: str, home: Path, models: list[str] | None = None, a_day: int = A_DAY):
        self.base, self.home = base.rstrip("/"), home
        self.models = models or (os.environ["NEWHERE_MODELS"].split(",") if os.environ.get("NEWHERE_MODELS") else MODELS)
        self.a_day = a_day
        self.calls = 0
        self.used: list[str] = []

    def ask(self, system: str, user: str, check):
        """Ask until `check` accepts the answer. `check` turns the JSON into something safe or raises ValueError."""
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        error = ""
        for _ in range(3):
            text = self._complete(messages)
            try:
                return check(read_json(text))
            except (ValueError, TypeError, KeyError, AttributeError) as wrong:
                error = str(wrong)
                with (self.home / "refused.log").open("a", encoding="utf-8") as log:
                    log.write(f"{self.used[-1:]} {error}\n{text}\n\n")
                messages += [{"role": "assistant", "content": text[:4000]}, {"role": "user", "content": f"That can't be used: {error} Answer again, JSON only."}]
        raise ValueError(f"No usable answer after three tries. Last problem: {error}")

    def _complete(self, messages: list[dict]) -> str:
        last = ""
        for turn in range(2):
            for name in self.models:
                self._left()
                began = time.time()
                try:
                    text = self._stream(name, messages)
                    self._count()  # OpenRouter does not count refused requests either
                    if text.strip():
                        self.used.append(name)
                        return text
                    last = f"{name}: empty answer"
                except urllib.error.HTTPError as problem:
                    last = f"{name}: {problem.code} {problem.read()[:300].decode(errors='replace')}"
                    if problem.code in (401, 402, 403):
                        raise ConnectionError(last) from None
                except (OSError, KeyError, IndexError, ValueError) as problem:
                    last = f"{name}: {problem}"
                finally:
                    with (self.home / "answers.log").open("a", encoding="utf-8") as log:
                        log.write(f"{datetime.datetime.now():%d %H:%M:%S} {time.time() - began:5.1f} s {name} {last[:160]}\n")
            time.sleep(20 * (turn + 1))
        raise ConnectionError(f"No model answered. Last problem: {last}")

    def _stream(self, name: str, messages: list[dict]) -> str:
        """Read the answer as it is written: the gateway drops a silent connection after two minutes.
        Thinking is off. With it on, these models took minutes over a README and chose the same steps."""
        body = {"model": name, "messages": messages, "temperature": 0.1, "max_tokens": 6000, "stream": True, "reasoning": {"enabled": False}}
        request = urllib.request.Request(self.base + "/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json", "X-Title": "New Here"})
        text, began = [], time.time()
        with urllib.request.urlopen(request, timeout=20) as reply:
            for line in reply:
                if time.time() - began > PATIENCE:
                    raise TimeoutError(f"no full answer in {PATIENCE} s")
                if not line.startswith(b"data: ") or line.strip() == b"data: [DONE]":
                    continue
                part = json.loads(line[6:])
                if part.get("error"):
                    raise ConnectionError(str(part["error"].get("message"))[:300])
                for choice in part.get("choices", []):
                    text.append(choice.get("delta", {}).get("content") or "")
        return "".join(text)

    def _spent(self) -> dict:
        today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
        file = self.home / "calls.json"
        spent = json.loads(file.read_text()) if file.exists() else {}
        return spent if spent.get("day") == today else {"day": today, "calls": 0}

    def _left(self) -> None:
        if self._spent()["calls"] >= self.a_day:
            raise OutOfCalls(f"All {self.a_day} model calls for today are used.")

    def _count(self) -> None:
        spent = self._spent()
        spent["calls"] += 1
        self.calls += 1
        (self.home / "calls.json").write_text(json.dumps(spent))


def read_json(text: str) -> dict:
    """The first complete JSON object in the answer. Models add fences, chatter, or the same answer twice."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    start = text.find("{")
    if start < 0:
        raise ValueError("There was no JSON.")
    try:
        answer, _ = json.JSONDecoder(strict=False).raw_decode(text[start:])
    except json.JSONDecodeError as problem:
        raise ValueError(f"The JSON is broken: {problem}") from None
    return answer
