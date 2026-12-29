"""Common tools: how a person would install them on Ubuntu, and what to call them in a README."""

from __future__ import annotations

import re
from dataclasses import dataclass

APT = "sudo apt-get update -qq && sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "


@dataclass(frozen=True)
class Tool:
    name: str
    commands: tuple[str, ...]
    install: str
    default: str = ""


TOOLS = [
    Tool("Node.js", ("node", "npm", "npx"), "curl -fsSL https://deb.nodesource.com/setup_{major}.x | sudo -E bash - >/dev/null && sudo apt-get install -y -qq nodejs", "24"),
    Tool("Python 3", ("python", "python3", "pip", "pip3"), APT + "python3 python3-pip python3-venv python-is-python3"),
    Tool("pnpm", ("pnpm",), "sudo npm install -g pnpm"),
    Tool("Yarn", ("yarn",), "sudo npm install -g yarn"),
    Tool("Bun", ("bun", "bunx"), "sudo npm install -g bun"),
    Tool("Deno", ("deno",), "sudo npm install -g deno"),
    Tool("uv", ("uv", "uvx"), "curl -LsSf https://astral.sh/uv/install.sh | sh && . ~/.local/bin/env"),
    Tool("Poetry", ("poetry",), APT + "pipx && pipx install poetry && export PATH=$HOME/.local/bin:$PATH"),
    Tool("Go", ("go",), "curl -fsSL https://go.dev/dl/$(curl -fsSL 'https://go.dev/VERSION?m=text' | head -1).linux-amd64.tar.gz | sudo tar -C /usr/local -xz && export PATH=$PATH:/usr/local/go/bin:$HOME/go/bin"),
    Tool("Rust", ("cargo", "rustc", "rustup"), APT + "build-essential && curl -fsSL https://sh.rustup.rs | sh -s -- -y --profile minimal && . ~/.cargo/env"),
    Tool("Java", ("java", "javac"), APT + "default-jdk-headless"),
    Tool("Maven", ("mvn",), APT + "maven"),
    Tool("Ruby", ("ruby", "gem", "bundle", "bundler"), APT + "ruby-full build-essential"),
    Tool("PHP", ("php",), APT + "php-cli php-mbstring php-xml php-curl php-zip"),
    Tool("Composer", ("composer",), APT + "composer"),
    Tool("Make", ("make",), APT + "make"),
    Tool("a C compiler", ("gcc", "cc", "g++", "clang"), APT + "build-essential"),
    Tool("CMake", ("cmake",), APT + "cmake build-essential"),
    Tool("jq", ("jq",), APT + "jq"),
    Tool("SQLite", ("sqlite3",), APT + "sqlite3"),
    Tool("FFmpeg", ("ffmpeg",), APT + "ffmpeg"),
    Tool("wget", ("wget",), APT + "wget"),
]
NAMES = {"nodejs": "node", "node.js": "node", "golang": "go", "rust": "cargo", "jdk": "java", "openjdk": "java", "c compiler": "gcc", "python 3": "python3"}
MISSING = re.compile(r"(?:^|[\s:/])([\w.+-]+): (?:command )?not found|env: [‘'\"]?([\w.+-]+)[’'\"]?: No such file|spawn ([\w.+-]+) ENOENT", re.M)


def find(name: str) -> Tool | None:
    name = name.lower().strip()
    name = NAMES.get(name, name)
    return next((t for t in TOOLS if name in t.commands or name == t.name.lower()), None)


def missing(output: str) -> Tool | None:
    """The known tool that this output says is not installed."""
    for match in MISSING.finditer(output):
        tool = find(next(g for g in match.groups() if g))
        if tool:
            return tool
    return None


def recipe(tool: Tool, version: str | None = None) -> str:
    major = (version or tool.default or "").split(".")[0]
    if tool.name == "Node.js" and int(major or 0) % 2:
        major = str(int(major) + 1)  # odd Node.js versions are short-lived, a person would take the next one
    return tool.install.replace("{major}", major)
