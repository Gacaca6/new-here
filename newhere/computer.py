"""The computer that forgets.

`Newcomer` is a second Sprite with an ephemeral disk: a cold stop throws the disk away and
the next start rebuilds it from a clean checkpoint. This Sprite is allowed to start, stop and
use it by service grants, so there is no token to steal on either side.

Commands go into one long-lived bash, like a single terminal window, so `cd`, `export` and
`source venv/bin/activate` behave as they would for a person.
"""

from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass

TAIL = 6000


@dataclass
class Result:
    code: int | None  # None: it was still running when we stopped waiting
    output: str
    seconds: float


class Computer:
    home = "/home/sam"

    def reset(self) -> float:
        raise NotImplementedError

    def sh(self, script: str, timeout: float = 60) -> tuple[int, str]:
        raise NotImplementedError

    # One terminal window -------------------------------------------------

    def open_terminal(self) -> None:
        self._n = 0
        self.sh(
            "mkdir -p ~/.nh && cd ~ && rm -f ~/.nh/* && mkfifo ~/.nh/in && "
            "(setsid sleep 86400 > ~/.nh/in 2>/dev/null < /dev/null & echo $! > ~/.nh/hold) && "
            "(setsid nohup bash --noprofile --norc < ~/.nh/in > ~/.nh/term.log 2>&1 & echo $! > ~/.nh/pid); sleep 0.2"
        )

    def type(self, command: str, timeout: float = 300) -> Result:
        """Type a command, wait for it to finish, and return what it printed."""
        n = self._send(command, background=False)
        began = time.time()
        code = self._wait(n, timeout)
        if code is None:
            self.sh("pkill -INT -P $(cat ~/.nh/pid); sleep 1; pkill -KILL -P $(cat ~/.nh/pid); true")
        return Result(code, self._output(n), round(time.time() - began, 1))

    def serve(self, command: str, timeout: float = 90) -> tuple[Result, list[int]]:
        """Start a command that keeps running. Returns the ports it opened."""
        before = self.ports()
        n = self._send(command, background=True)
        began = time.time()
        opened: list[int] = []
        code = None
        while time.time() - began < timeout:
            code = self._wait(n, 1.5)
            opened = [p for p in self.ports() if p not in before]
            if code is not None or opened:
                break
        if opened and code is None:
            time.sleep(1.5)  # some servers open a second port a moment later
            opened = [p for p in self.ports() if p not in before]
        return Result(code, self._output(n), round(time.time() - began, 1)), opened

    def visit(self, address: str) -> tuple[int, str]:
        """Open an address on that computer. Returns the HTTP status (0: nothing there) and the page title."""
        code, out = self.sh(
            f"curl -sSL -m 20 -o ~/.nh/page -w '%{{http_code}}' {_quote(address)} 2>/dev/null; echo; head -c 200000 ~/.nh/page 2>/dev/null", 30
        )
        status, _, page = out.partition("\n")
        title = re.search(r"<title[^>]*>([^<]{1,120})", page, re.I)
        return (int(status) if status.strip().isdigit() else 0), (title.group(1).strip() if title else "")

    def write(self, path: str, content: str) -> Result:
        data = base64.b64encode(content.encode()).decode()
        return self.type(f"mkdir -p \"$(dirname {_quote(path)})\" && echo {data} | base64 -d > {_quote(path)}", 30)

    def ports(self) -> list[int]:
        _, out = self.sh("cat /proc/net/tcp /proc/net/tcp6 2>/dev/null")
        found = set()
        for line in out.splitlines():
            parts = line.split()
            if len(parts) > 3 and parts[3] == "0A":
                found.add(int(parts[1].rsplit(":", 1)[1], 16))
        return sorted(found)

    def _send(self, command: str, background: bool) -> int:
        self._n += 1
        n = self._n
        data = base64.b64encode(command.encode()).decode()
        run = f'eval "$(cat ~/.nh/cmd.{n})" > ~/.nh/out.{n} 2>&1 < /dev/null; echo $? > ~/.nh/tmp.{n}; mv ~/.nh/tmp.{n} ~/.nh/code.{n}'
        line = f"( {run} ) &" if background else run
        wrapped = base64.b64encode((line + "\n").encode()).decode()
        self.sh(f"echo {data} | base64 -d > ~/.nh/cmd.{n}; echo {wrapped} | base64 -d > ~/.nh/in")
        return n

    def _wait(self, n: int, timeout: float) -> int | None:
        deadline = time.time() + timeout
        while True:
            left = max(0.5, min(25, deadline - time.time()))
            _, out = self.sh(
                f"for i in $(seq {int(left * 5) + 1}); do [ -f ~/.nh/code.{n} ] && break; "
                f"kill -0 $(cat ~/.nh/pid) 2>/dev/null || {{ echo 1 > ~/.nh/code.{n}; break; }}; sleep 0.2; done; cat ~/.nh/code.{n} 2>/dev/null",
                left + 20,
            )
            if out.strip().lstrip("-").isdigit():
                return int(out.strip())
            if time.time() >= deadline:
                return None

    def _output(self, n: int) -> str:
        _, out = self.sh(f"f=~/.nh/out.{n}; s=$(stat -c %s $f 2>/dev/null || echo 0); if [ $s -gt {TAIL * 2} ]; then head -c {TAIL // 3} $f; echo; echo '[...]'; tail -c {TAIL} $f; else cat $f 2>/dev/null; fi")
        return clean(out)


class Newcomer(Computer):
    """The forgetful Sprite, controlled from inside the notebook Sprite."""

    def __init__(self, name: str = "newcomer"):
        self.name = name

    def reset(self) -> float:
        began = time.time()
        subprocess.run(["sprite-env", "sprite", "stop", self.name, "--cold"], capture_output=True, timeout=60)
        for _ in range(20):  # the platform answers 500 for a moment after a cold stop
            time.sleep(0.8)
            try:
                code, out = self.sh("test ! -e ~/.nh && echo new", 20)
            except (ConnectionError, subprocess.TimeoutExpired):
                continue
            if out.strip() == "new":
                self.open_terminal()
                return round(time.time() - began, 1)
        raise ConnectionError("The clean computer did not come back empty.")

    def sleep(self) -> None:
        subprocess.run(["sprite-env", "sprite", "stop", self.name, "--cold"], capture_output=True, timeout=60)

    def sh(self, script: str, timeout: float = 60) -> tuple[int, str]:
        done = subprocess.run(
            ["sprite-env", "sprite", "exec", self.name, "--user", "sam", "--cwd", "/home/sam",
             "--timeout-ms", str(int(timeout * 1000)), "--max-output-bytes", "600000", "--", "/bin/bash", "-c", script],
            capture_output=True, text=True, timeout=timeout + 15,
        )
        for line in reversed(done.stdout.splitlines()):
            event = json.loads(line)
            if event.get("type") == "exec":
                return event.get("exit_status", 1), event.get("stdout", "")
        raise ConnectionError((done.stderr or done.stdout)[-300:])


class Scratch(Computer):
    """A temporary folder on this computer, for tests. It does not isolate anything: never use it on a stranger's code."""

    def __init__(self):
        self.home = ""

    def reset(self) -> float:
        self.close()
        self.home = tempfile.mkdtemp(prefix="newhere-")
        self.open_terminal()
        return 0.0

    def close(self) -> None:
        if self.home:
            self.sh("kill $(cat ~/.nh/hold) -- -$(cat ~/.nh/pid) 2>/dev/null; kill -- -$(cat ~/.nh/pid) 2>/dev/null; true")
            shutil.rmtree(self.home, ignore_errors=True)
            self.home = ""

    def sh(self, script: str, timeout: float = 60) -> tuple[int, str]:
        env = {"HOME": self.home, "PATH": os.environ["PATH"], "LANG": "C.UTF-8"}
        done = subprocess.run(["bash", "-c", script], cwd=self.home, env=env, capture_output=True, text=True, timeout=timeout + 15, errors="replace")
        return done.returncode, done.stdout


def clean(output: str) -> str:
    """Drop colours and progress bars, and keep the end, where errors are."""
    output = re.sub(r"\x1b\][^\x07]*\x07|\x1b\[[0-9;?]*[A-Za-z]|\x1b[()][AB0]", "", output)
    lines = [line.rsplit("\r", 1)[-1] if "\r" in line.rstrip("\r") else line.rstrip("\r") for line in output.split("\n")]
    return "\n".join(lines).strip()


def _quote(text: str) -> str:
    return "'" + text.replace("'", "'\\''") + "'"
