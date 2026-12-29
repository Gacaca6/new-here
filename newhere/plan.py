"""Ask the model which lines a newcomer would follow, then check every one of them.

The model answers with ids only. Unknown ids, invented file names and quotes that are
not on the page are refused here, in code, so nothing it makes up can reach a computer.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

from .readme import Readme

RUN, SERVE, WRITE, PERSON = "run", "serve", "write", "person"
KINDS = {RUN, SERVE, WRITE, PERSON}

SYSTEM = """You help a newcomer follow a project's README on a clean Ubuntu 24.04 computer.
They have git, curl and a terminal, and nothing else. They know only what the README says.

Choose the ONE shortest path the README gives to see the project working on their own computer.
- Prefer the main quick start. If there are alternatives (npm or yarn, pip or uv, local or Docker), choose the first one that needs no Docker, no paid account and no graphics card.
- Skip deployment, publishing, contributing, tests and optional extras, unless running the tests or the command line tool is the only way to see it work.
- Never skip a step the README asks for because you know it would fail, and never fix the README. If something looks wrong or missing, leave it exactly so. Finding that out is the newcomer's job.

Answer with JSON only:
{
 "promise": "in at most 15 plain words, what works at the end",
 "starts_with_code": true or false,   // false when you install a published package and never need this repository's files
 "needs": [{"tool": "node", "version": "20", "line": 12}],   // only tools the README itself says you must have, version as written or null
 "steps": [{"use": "C3", "kind": "run", "why": "at most 10 plain words"}]
}
Kinds:
- "run": a command that finishes by itself. "use" is a C id, or an S id when the command is only given inline.
- "serve": a command that keeps running, such as a development server. Add "address": the http://localhost address the README gives, or null.
- "write": the reader saves a block to a file. "use" is a B id. Add "file": the path as the README names it.
- "person": only a person can do this: get an API key, sign in, buy something, use a phone. "use" is any id near it. Use it only when the path cannot go on without it.
Use only ids from the list. Keep the README's order. At most 15 steps."""


@dataclass
class Step:
    use: str
    kind: str
    text: str
    line: int
    end: int
    why: str = ""
    file: str | None = None
    address: str | None = None


@dataclass
class Plan:
    promise: str
    starts_with_code: bool
    needs: list[dict] = field(default_factory=list)
    steps: list[Step] = field(default_factory=list)

    def as_dict(self) -> dict:
        return asdict(self)


class Refused(ValueError):
    """The model's answer pointed at something that is not on the page."""


def question(readme: Readme) -> str:
    listed = [f"{s.id} (line {s.line}): {s.text}" for s in readme.commands]
    listed += [f"{s.id} (line {s.line}): {s.text}" for s in readme.spans if _maybe_command(s.text)]
    listed += [f"{s.id} (lines {s.line}-{s.end}, {s.lang or 'no language'}): {s.text[:80]!r}..." for s in readme.blocks]
    return "README, with line numbers:\n\n" + readme.numbered()[:60000] + "\n\nIds you may use:\n" + "\n".join(listed)


def check(answer: dict, readme: Readme) -> Plan:
    if not isinstance(answer, dict) or not isinstance(answer.get("steps"), list):
        raise Refused('The answer needs a "steps" list.')
    steps = []
    for n, raw in enumerate(answer["steps"][:15], 1):
        kind, use = raw.get("kind"), str(raw.get("use", ""))
        snippet = readme.get(use)
        if kind not in KINDS:
            raise Refused(f"Step {n}: unknown kind {kind!r}.")
        if snippet is None:
            raise Refused(f"Step {n}: there is no {use!r} on the page.")
        if kind in (RUN, SERVE) and use.startswith("B"):
            raise Refused(f"Step {n}: {use} is a block. Use the C ids for its commands, one step each.")
        file = raw.get("file") if kind == WRITE else None
        if kind == WRITE and (not file or not _names(readme, file)):
            raise Refused(f"Step {n}: the README does not name a file called {file!r}.")
        address = raw.get("address") if kind == SERVE else None
        if address and not _names(readme, re.sub(r"^https?://|/$", "", address)):
            address = None
        steps.append(Step(use, kind, snippet.text, snippet.line, snippet.end, str(raw.get("why", ""))[:120], file, address))
    needs = []
    for need in answer.get("needs") or []:
        line = need.get("line")
        tool = str(need.get("tool", "")).lower().strip()
        if tool and isinstance(line, int) and 1 <= line <= len(readme.lines) and _mentions(readme.lines[line - 1], tool):
            version = need.get("version")
            digits = re.search(r"\d+(\.\d+)*", str(version)) if version else None
            on_line = digits and digits.group(0) in readme.lines[line - 1]
            needs.append({"tool": tool, "version": digits.group(0) if on_line else None, "line": line})
    return Plan(str(answer.get("promise", ""))[:160], bool(answer.get("starts_with_code", True)), needs, steps)


def make(readme: Readme, model) -> Plan:
    return model.ask(SYSTEM, question(readme), lambda answer: check(answer, readme))


ALIASES = {"node": ("node", "nodejs", "npm"), "python": ("python",), "java": ("java", "jdk"), "go": ("go", "golang"), "rust": ("rust", "cargo")}


def _mentions(line: str, tool: str) -> bool:
    names = next((names for key, names in ALIASES.items() if tool.startswith(key)), (tool,))
    return any(name in line.lower() for name in names)


def _names(readme: Readme, words: str) -> bool:
    return words.lower() in readme.text.lower()


def _maybe_command(text: str) -> bool:
    return " " in text or text.startswith("./") or text in {"make", "yarn", "pytest", "npm", "cargo"}
