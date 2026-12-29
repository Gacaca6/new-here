"""Follow the plan on the forgetful computer, one command at a time.

The rule: only what is on the page. When a step fails, a helper who knows things may get the
newcomer moving again, and every such rescue is written down as a gap in the README. A gap
counts as understood only if the rescue worked.
"""

from __future__ import annotations

import re
import time
from dataclasses import asdict, dataclass, field

from . import tools
from .computer import Computer, Result
from .plan import PERSON, RUN, SERVE, WRITE, Plan, Step
from .readme import Readme, placeholder

CLEAR, HELPED, STOPPED = "clear", "helped", "stopped"

HELPER = """A newcomer is following a README on a clean Ubuntu 24.04 computer (user "sam", sudo works, no screen, no Docker).
One step did not work. You are the experienced friend beside them. Find the smallest thing that gets them moving, and say what the README should have told them.

Answer with JSON only:
{
 "why": "one or two short plain sentences a beginner understands: what went wrong and what the README left out",
 "kind": "missing_step" | "wrong_command" | "wrong_address" | "missing_file" | "needs_person" | "broken_project" | "this_computer",
 "commands": ["at most 4 commands to type in the same terminal"],
 "instead": true or false      // true: these commands replace the failed step. false: they come before it and the step is then tried again.
}
- needs_person: only a person can get past this (an API key, an account, a paid service). No commands.
- broken_project: the README is right but the code or a dependency is broken. Give a command only if it truly gets past it.
- this_computer: a limit of this small test computer (no screen, no Docker, too little memory). No commands.
- Commands must be complete and real: no placeholders, no editors, nothing that waits for a keypress. Never use a command that only hides the error."""

KINDS = {"missing_step", "wrong_command", "wrong_address", "missing_file", "needs_person", "broken_project", "this_computer"}


@dataclass
class Gap:
    kind: str
    line: int
    command: str
    output: str
    why: str
    rescue: list[str] = field(default_factory=list)
    instead: bool = False
    solved: bool = False


@dataclass
class Walk:
    outcome: str = STOPPED
    why: str = ""
    events: list[dict] = field(default_factory=list)
    gaps: list[Gap] = field(default_factory=list)
    seconds: float = 0.0
    page: dict | None = None

    def as_dict(self) -> dict:
        return asdict(self)


class Walker:
    def __init__(self, computer: Computer, readme: Readme, plan: Plan, repo: str, commit: str = "", model=None, step_limit: float = 300):
        self.computer, self.readme, self.plan = computer, readme, plan
        self.repo, self.commit, self.model = repo, commit, model
        self.step_limit = step_limit
        self.walk = Walk()

    @property
    def url(self) -> str:
        return f"https://github.com/{self.repo}"

    @property
    def folder(self) -> str:
        return self.repo.split("/")[-1]

    def go(self) -> Walk:
        began = time.time()
        try:
            self._go()
        finally:
            self.walk.seconds = round(time.time() - began, 1)
        return self.walk

    def _go(self) -> None:
        if not self.plan.steps:
            self._stop("The README has no steps to follow on a computer.")
            return
        for need in self.plan.needs:
            tool = tools.find(need["tool"])
            if tool and not self._install(tool, need["version"], need["line"], declared=True):
                return
        cloned = any("git clone" in s.text for s in self.plan.steps)
        if self.plan.starts_with_code and not cloned:
            if not self._get_code():
                return
        for step in self.plan.steps:
            if not self._step(step):
                return
        self.walk.outcome = HELPED if self.walk.gaps else CLEAR

    # Steps ---------------------------------------------------------------

    def _step(self, step: Step) -> bool:
        if step.kind == PERSON:
            self._note(step, "person", None)
            return self._gap(step, step.text, Result(None, "", 0), kind="needs_person", why=step.why or "Only a person can do this step.")
        if step.kind == WRITE:
            result = self.computer.write(step.file, step.text)
            self._note(step, f"save {step.file}", result)
            return result.code == 0 or self._rescue(step, f"save the block as {step.file}", result)
        blank = placeholder(step.text)
        if blank and "git clone" in step.text:
            self._note(step, step.text, None, note=f"“{blank}” is not a real address")
            ok = self._send(f"git clone {self.url}.git", step, by="helper").code == 0
            self.walk.gaps.append(Gap("wrong_command", step.line, step.text, "", f"“{blank}” is a blank to fill in. A newcomer can't copy and paste this line.",
                                      [f"git clone {self.url}.git"], True, ok))
            self._pin()
            return ok or self._stop("The code could not be downloaded.")
        if blank and step.kind == RUN and not re.search(r"\becho\b|\bcp\b", step.text):
            return self._rescue(step, step.text, Result(None, f"“{blank}” has to be replaced, and the README does not say with what.", 0))
        if step.kind == SERVE:
            return self._serve(step, step.text)
        return self._run(step)

    def _run(self, step: Step) -> bool:
        result = self._attempt(step, step.text)
        if "git clone" in step.text and result.code == 0:
            self._pin()
        return result.code == 0 or self._rescue(step, step.text, result)

    def _serve(self, step: Step, command: str, rescued: bool = False) -> bool:
        result, ports = self.computer.serve(command)
        while result.code not in (None, 0):
            tool = tools.missing(result.output)
            if not tool or not self._undeclared(tool, step, command, result):
                break
            result, ports = self.computer.serve(command)
        self._note(step, command, result, ports=ports)
        if not ports:
            if result.code == 0:
                return True  # it finished on its own, so it was not a server after all
            if result.code is None and not step.address:
                return True  # still running without an error, and the README promises no address
            return False if rescued else self._rescue(step, command, result)
        return self._look(step, result, ports, rescued)

    def _look(self, step: Step, result: Result, ports: list[int], rescued: bool) -> bool:
        said = step.address
        address = said if said and said.startswith("http") else (f"http://{said}" if said else f"http://localhost:{ports[0]}")
        status, title = self.computer.visit(address)
        self.walk.page = {"address": address, "status": status, "title": title}
        self.walk.events.append({"kind": "visit", "line": step.line, "text": address, "code": status, "output": title, "by": "newcomer"})
        if 200 <= status < 400:
            return True
        for port in ports:
            other = f"http://localhost:{port}"
            code, title = self.computer.visit(other)
            if said and 200 <= code < 400:
                self.walk.page = {"address": other, "status": code, "title": title}
                self.walk.events.append({"kind": "visit", "line": step.line, "text": other, "code": code, "output": title, "by": "helper"})
                line = next((n for n, text in enumerate(self.readme.lines, 1) if re.sub(r"^https?://|/$", "", said) in text), step.line)
                self.walk.gaps.append(Gap("wrong_address", line, address, result.output[-800:], f"The README says {address}, but the project answers on {other}.", [], True, True))
                return True
        return False if rescued else self._rescue(step, step.text, Result(1, f"The page {address} answered with status {status}.\n{result.output[-1500:]}", result.seconds))

    # Rescue ----------------------------------------------------------------

    def _attempt(self, step: Step, command: str) -> Result:
        result = self._send(command, step)
        while result.code not in (0, None):
            tool = tools.missing(result.output)
            if not tool or not self._undeclared(tool, step, command, result):
                break
            result = self._send(command, step)
        return result

    def _undeclared(self, tool: tools.Tool, step: Step, command: str, result: Result) -> bool:
        """The page never said this tool was needed. Install it and write that down."""
        if any(g.kind == "assumed_tool" and tool.name in g.why for g in self.walk.gaps):
            return False
        if self.model is None:
            return False
        version = self._wanted(tool)
        named = f"{tool.name} {version} or newer" if version else tool.name
        gap = Gap("assumed_tool", step.line, command, result.output[-800:], f"The README never says you need {named}.", [], False, False)
        self.walk.gaps.append(gap)
        gap.solved = self._install(tool, version, step.line, declared=False)
        return gap.solved

    def _wanted(self, tool: tools.Tool) -> str | None:
        """The version the project itself asks for, read from its own files."""
        if tool.name != "Node.js":
            return None
        _, out = self.computer.sh(f"cat ~/{self.folder}/.nvmrc 2>/dev/null; grep -A3 '\"engines\"' ~/{self.folder}/package.json 2>/dev/null | grep '\"node\"'")
        found = re.search(r"(\d+)", out)
        return found.group(1) if found and 10 <= int(found.group(1)) <= 40 else None

    def _rescue(self, step: Step, command: str, result: Result) -> bool:
        if self.model is None:
            return self._stop(f"Line {step.line} did not work.")
        tried: list[str] = []
        last = None
        for _ in range(3):
            try:
                advice = self.model.ask(HELPER, self._situation(step, command, result, tried), check_advice)
            except ValueError:
                break
            gap = Gap(advice["kind"], step.line, command, result.output[-1200:], advice["why"], advice["commands"], advice["instead"])
            if advice["kind"] in ("needs_person", "this_computer") or not advice["commands"]:
                self.walk.gaps.append(gap)
                return self._stop(advice["why"])
            if self._try_rescue(gap, step, command):
                gap.solved = True
                self.walk.gaps.append(gap)
                return True
            last = gap
            tried.append(" ; ".join(advice["commands"]) + " -> " + self.walk.events[-1]["output"][-500:])
        if last:
            self.walk.gaps.append(last)
        return self._stop(f"Line {step.line} did not work, and I found no way past it.")

    def _try_rescue(self, gap: Gap, step: Step, command: str) -> bool:
        serving = step.kind == SERVE
        for n, line in enumerate(gap.rescue):
            last = gap.instead and n == len(gap.rescue) - 1
            if serving and last:
                return self._serve(step, line, rescued=True)
            if self._send(line, step, by="helper").code != 0:
                return False
        if gap.instead:
            return True
        if serving:
            return self._serve(step, command, rescued=True)
        if step.kind == WRITE:
            return self.computer.write(step.file, step.text).code == 0
        return self._send(command, step).code == 0

    def _situation(self, step: Step, command: str, result: Result, tried: list[str]) -> str:
        _, files = self.computer.sh(f"cd ~/{self.folder} 2>/dev/null && git ls-files 2>/dev/null | head -80; echo; cat package.json pyproject.toml 2>/dev/null | head -c 3000")
        history = "\n".join(f"{e['by']}$ {e['text']}   [exit {e['code']}]" for e in self.walk.events if e["kind"] == "command")
        status = "still running after the time limit" if result.code is None else f"exit {result.code}"
        return (
            f"Project: {self.url}\n\nREADME:\n{self.readme.numbered()[:20000]}\n\nTyped so far:\n{history}\n\n"
            f"Step that failed (README line {step.line}): {command}\nResult: {status}\n{result.output[-3500:]}\n\n"
            f"Files in the project:\n{files[:5000]}\n" + ("\nAlready tried, did not work:\n" + "\n".join(tried) if tried else "")
        )

    # Small things ----------------------------------------------------------

    def _install(self, tool: tools.Tool, version: str | None, line: int, declared: bool) -> bool:
        _, have = self.computer.sh(f"bash -lc 'command -v {tool.commands[0]}'")
        if have.strip():
            return True
        result = self.computer.type(tools.recipe(tool, version), self.step_limit)
        self.walk.events.append({"kind": "install", "line": line, "text": tool.name if not version or tool.name.endswith(f" {version}") else f"{tool.name} {version}", "code": result.code,
                                 "output": result.output[-600:] if result.code else "", "seconds": result.seconds, "by": "newcomer" if declared else "helper"})
        return result.code == 0 or self._stop(f"{tool.name} could not be installed on the test computer.")

    def _get_code(self) -> bool:
        result = self.computer.type(f"git clone -q {self.url}.git && cd {self.folder}", 180)
        self.walk.events.append({"kind": "code", "line": 0, "text": f"git clone {self.url}.git", "code": result.code, "output": result.output, "seconds": result.seconds, "by": "newcomer"})
        if result.code != 0:
            return self._stop("The code could not be downloaded.")
        self._pin()
        return True

    def _pin(self) -> None:
        """Use the exact version we are testing, not whatever was pushed a minute ago."""
        if self.commit:
            self.computer.sh(f"cd ~/{self.folder} && git checkout -q {self.commit}")

    def _send(self, command: str, step: Step, by: str = "newcomer") -> Result:
        result = self.computer.type(command, self.step_limit)
        self._note(step, command, result, by=by)
        return result

    def _note(self, step: Step, text: str, result: Result | None, by: str = "newcomer", ports=None, note: str = "") -> None:
        self.walk.events.append({
            "kind": "command", "line": step.line, "text": text, "by": by, "code": result.code if result else None,
            "output": (result.output[-1500:] if result else note), "seconds": result.seconds if result else 0, **({"ports": ports} if ports is not None else {}),
        })

    def _gap(self, step: Step, command: str, result: Result, kind: str, why: str) -> bool:
        self.walk.gaps.append(Gap(kind, step.line, command, result.output, why))
        return self._stop(why)

    def _stop(self, why: str) -> bool:
        self.walk.outcome, self.walk.why = STOPPED, why
        return False


def check_advice(answer: dict) -> dict:
    kind = answer.get("kind")
    if kind not in KINDS:
        raise ValueError(f"Unknown kind {kind!r}.")
    commands = [str(c).strip() for c in (answer.get("commands") or []) if str(c).strip()][:4]
    for command in commands:
        blank = placeholder(command)
        if blank:
            raise ValueError(f"The command {command!r} still has a blank in it: {blank}.")
        if re.search(r"\|\|\s*true\b", command):
            raise ValueError("A command that hides its own error is not a rescue.")
    return {"why": str(answer.get("why", "")).strip()[:400], "kind": kind, "commands": commands, "instead": bool(answer.get("instead"))}
