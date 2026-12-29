"""Turn what went wrong into a small edit of the README.

The model writes the sentence. Code decides whether it may stay: the edit has to be small,
and every command it adds must be one that already worked on the clean computer.
"""

from __future__ import annotations

import difflib
import re

from .readme import Readme, parse, placeholder
from .walk import Gap

MAX_ADDED, MAX_REMOVED = 24, 10
FIXABLE = {"assumed_tool", "missing_step", "wrong_command", "wrong_address", "missing_file"}

WRITER = """You maintain a README. A newcomer followed it on a clean computer and got stuck at the places below. Fix only those places.

Answer with JSON only:
{"summary": "one plain sentence, at most 25 words, saying what you changed", "edits": [{"replace": [12, 14], "text": "new lines"}, {"after": 20, "text": "new lines"}]}
- "replace" swaps lines first to last. "after" adds lines after that line. Line numbers are those shown.
- When you replace lines inside a code block, keep the ``` lines as they are.
- Match the README's own tone, heading style and list style. Be brief: a newcomer needs the missing fact, not an essay.
- Put a needed tool where the reader sees it before the first command. Give its minimum version if it is given below.
- Use only the working commands listed below. Do not invent others, and do not mention tests, robots or this request.
- Leave everything else exactly as it is."""


class NotAllowed(ValueError):
    pass


def question(readme: Readme, gaps: list[Gap]) -> str:
    places = []
    for n, gap in enumerate(gaps, 1):
        how = "in place of it" if gap.instead else "before it"
        worked = f"\n   What worked, {how}:\n" + "\n".join(f"   {c}" for c in gap.rescue) if gap.rescue else ""
        places.append(f"{n}. Line {gap.line}: {gap.command}\n   {gap.why}{worked}")
    return "README, with line numbers:\n\n" + readme.numbered() + "\n\nWhere the newcomer got stuck:\n" + "\n".join(places)


def apply(readme: Readme, answer: dict, gaps: list[Gap], worked: list[str]) -> tuple[str, str]:
    edits = answer.get("edits")
    if not isinstance(edits, list) or not edits:
        raise NotAllowed('The answer needs "edits".')
    lines = list(readme.lines)
    spans = []
    for edit in edits:
        text = str(edit.get("text", "")).strip("\n").split("\n")
        if "replace" in edit:
            first, last = (int(x) for x in edit["replace"])
        else:
            first = int(edit.get("after", -1)) + 1
            last = first - 1
            above = next((line for line in reversed(lines[:last]) if line.strip()), "")
            below = next((line for line in lines[last:] if line.strip()), "")
            if above.rstrip().endswith(":") and below.lstrip().startswith("```") and not (text[0].startswith("```") or lines[last - 1].startswith("```")):
                raise NotAllowed(f"Line {last} introduces the commands below it. Put new sentences before the line that ends with a colon.")
        if not (1 <= first <= len(lines) + 1 and first - 1 <= last <= len(lines)):
            raise NotAllowed(f"Lines {first} to {last} are not in the README.")
        spans.append((first, last, text))
    spans.sort(key=lambda s: s[0], reverse=True)
    for (first, _, _), (_, last, _) in zip(spans, spans[1:]):
        if last >= first:
            raise NotAllowed("Two edits touch the same lines.")
    for first, last, text in spans:
        lines[first - 1:last] = text
    new = "\n".join(lines) + ("\n" if readme.text.endswith("\n") else "")
    guard(readme, new, worked)
    return new, " ".join(str(answer.get("summary", "")).split())[:240]


def guard(readme: Readme, new: str, worked: list[str]) -> None:
    changed = [line for line in difflib.ndiff(readme.lines, new.splitlines()) if line[:2] in ("+ ", "- ")]
    added = sum(line.startswith("+ ") and bool(line[2:].strip()) for line in changed)
    removed = sum(line.startswith("- ") and bool(line[2:].strip()) for line in changed)
    if not changed:
        raise NotAllowed("Nothing changed.")
    if added > MAX_ADDED or removed > MAX_REMOVED:
        raise NotAllowed(f"Too big: {added} lines added and {removed} removed. The limits are {MAX_ADDED} and {MAX_REMOVED}.")
    after = parse(new)
    if new.count("```") % 2 != readme.text.count("```") % 2:
        raise NotAllowed("A code block is left open.")
    allowed = {_plain(c.text) for c in readme.commands} | {_plain(part) for command in worked for part in _parts(command)}
    for command in after.commands:
        for part in _parts(command.text):
            if _plain(part) not in allowed and _plain(command.text) not in allowed:
                raise NotAllowed(f"The command {part!r} never ran on the clean computer, so it can't go into the README.")
        if placeholder(command.text) and command.text not in {c.text for c in readme.commands}:
            raise NotAllowed("A new command still has a blank to fill in.")


def write(readme: Readme, gaps: list[Gap], worked: list[str], model) -> tuple[str, str]:
    return model.ask(WRITER, question(readme, gaps), lambda answer: apply(readme, answer, gaps, worked))


def diff(old: str, new: str) -> str:
    return "\n".join(difflib.unified_diff(old.splitlines(), new.splitlines(), "README.md (before)", "README.md (after)", lineterm="", n=2))


def _parts(command: str) -> list[str]:
    return [command] + [p for p in re.split(r"\s*(?:&&|;|\n)\s*", command) if p.strip()]


def _plain(command: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\s+#.*$", "", command)).strip()
