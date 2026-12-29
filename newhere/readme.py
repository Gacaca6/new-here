"""Read a README the way a newcomer does: what does it tell me to type?

Every command, code block and inline snippet gets an id (C1, B1, S1). The AI model
may only answer with these ids, so it can point at the page but never add to it.
"""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass, field

SHELL = {"sh", "bash", "shell", "console", "zsh", "terminal", "shell-session", "shellsession", "cmd", "text", "txt", ""}
SESSION = {"console", "shell-session", "shellsession", "terminal"}
FENCE = re.compile(r"^(\s*)(`{3,}|~{3,})\s*([^\s`{]*)")
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1")
PROMPT = re.compile(r"^\s*[$%❯➜]\s+")


@dataclass(frozen=True)
class Snippet:
    id: str
    text: str
    line: int
    end: int
    lang: str = ""


@dataclass
class Readme:
    text: str
    lines: list[str] = field(default_factory=list)
    commands: list[Snippet] = field(default_factory=list)
    blocks: list[Snippet] = field(default_factory=list)
    spans: list[Snippet] = field(default_factory=list)

    def get(self, snippet_id: str) -> Snippet | None:
        for group in (self.commands, self.spans, self.blocks):
            for snippet in group:
                if snippet.id == snippet_id:
                    return snippet
        return None

    def numbered(self) -> str:
        return "\n".join(f"{n:>4}  {line}" for n, line in enumerate(self.lines, 1))


def parse(text: str) -> Readme:
    readme = Readme(text=text, lines=text.splitlines())
    lines = readme.lines
    i = 0
    while i < len(lines):
        opened = FENCE.match(lines[i])
        if not opened:
            for span in re.finditer(r"(?<!`)`([^`\n]+)`(?!`)", lines[i]):
                readme.spans.append(Snippet(f"S{len(readme.spans) + 1}", span.group(1).strip(), i + 1, i + 1))
            i += 1
            continue
        indent, mark, lang = opened.group(1), opened.group(2), opened.group(3).lower()
        start = i + 1
        end = start
        while end < len(lines) and not _closes(lines[end], mark):
            end += 1
        body = [_outdent(line, indent) for line in lines[start:end]]
        if body:
            readme.blocks.append(Snippet(f"B{len(readme.blocks) + 1}", "\n".join(body), start + 1, end, lang))
        if lang in SHELL:
            for text_, first, last in commands_in(body, lang):
                readme.commands.append(Snippet(f"C{len(readme.commands) + 1}", text_, start + first + 1, start + last + 1, lang))
        i = end + 1
    return readme


def commands_in(body: list[str], lang: str = "") -> list[tuple[str, int, int]]:
    """Split a shell block into whole commands: (text, first line, last line), counted from 0."""
    session = lang in SESSION or any(PROMPT.match(line) for line in body)
    prompted = session and any(PROMPT.match(line) for line in body)
    found: list[tuple[str, int, int]] = []
    i = 0
    while i < len(body):
        line = body[i]
        stripped = PROMPT.sub("", line).rstrip()
        if not stripped.strip() or stripped.lstrip().startswith("#") or (prompted and not PROMPT.match(line)):
            i += 1
            continue
        end = i
        text = stripped
        while not _whole(text) and end + 1 < len(body):
            end += 1
            text += "\n" + (re.sub(r"^\s*>\s?", "", body[end]) if prompted else body[end])
        if not _whole(text):
            text, end = stripped, i
        found.append((text.strip(), i, end))
        i = end + 1
    return found


def _whole(text: str) -> bool:
    if re.search(r"(?<!\\)(\\\\)*\\$", text) or re.search(r"(&&|\|\||\|)\s*$", text):
        return False
    heredoc = HEREDOC.search(text)
    if heredoc:
        return any(line.strip() == heredoc.group(2) for line in text.split("\n")[1:])
    try:
        shlex.split(text, comments=True)
    except ValueError:
        return False
    return True


def _closes(line: str, mark: str) -> bool:
    bare = line.strip()
    return len(bare) >= len(mark) and set(bare) == {mark[0]}


def _outdent(line: str, indent: str) -> str:
    return line[len(indent):] if line.startswith(indent) else line.lstrip()


PLACEHOLDER = re.compile(
    r"<[A-Za-z][^<>|&;\n]*>|\[(?:your|my)[^\]\n]*\]|(?<!\$)\{\{?[a-z][\w -]*\}?\}"
    r"|\b(?:your|my)[-_]?(?:org|user|username|name|account|api[-_]?key|key|token|repo|project|fork|domain|password)\b"
    r"|\bYOUR_[A-Z_]+\b|\bx{4,}\b|/path/to/",
    re.IGNORECASE,
)


def placeholder(command: str) -> str | None:
    """The part of a command that a person was meant to replace, if any."""
    without_heredoc = command.split("<<", 1)[0]
    match = PLACEHOLDER.search(without_heredoc)
    return match.group(0) if match else None
