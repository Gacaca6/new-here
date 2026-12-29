"""GitHub through the Sprites connector. No token on this computer."""

from __future__ import annotations

import base64
import json
import subprocess
import urllib.error
import urllib.request


class GitHub:
    def __init__(self, base: str):
        self.base = base.rstrip("/")

    def call(self, method: str, path: str, body: dict | None = None):
        request = urllib.request.Request(
            self.base + path, json.dumps(body).encode() if body is not None else None,
            {"Accept": "application/vnd.github+json", "Content-Type": "application/json", "User-Agent": "new-here"}, method=method,
        )
        with urllib.request.urlopen(request, timeout=60) as reply:
            raw = reply.read()
        return json.loads(raw) if raw else None

    def get(self, path: str):
        return self.call("GET", path)

    def repo(self, name: str) -> dict:
        return self.get(f"/repos/{name}")

    def head(self, name: str, branch: str) -> str:
        return self.get(f"/repos/{name}/commits/{branch}")["sha"]

    def readme(self, name: str, commit: str) -> tuple[str, str]:
        """The README's path and text."""
        found = self.get(f"/repos/{name}/readme?ref={commit}")
        return found["path"], base64.b64decode(found["content"]).decode("utf-8", errors="replace").replace("\r\n", "\n")

    def put(self, name: str, path: str, content: str, message: str, branch: str) -> None:
        body = {"message": message, "content": base64.b64encode(content.encode()).decode(), "branch": branch}
        try:
            body["sha"] = self.get(f"/repos/{name}/contents/{path}?ref={branch}")["sha"]
        except urllib.error.HTTPError as missing:
            if missing.code != 404:
                raise
        self.call("PUT", f"/repos/{name}/contents/{path}", body)

    def suggest(self, name: str, base: str, commit: str, path: str, content: str, title: str, text: str) -> str:
        """Open a pull request, or refresh the one that is already open. Returns its address."""
        owner = name.split("/")[0]
        branch = "new-here/readme"
        ref = f"/repos/{name}/git/refs/heads/{branch}"
        try:
            self.get(f"/repos/{name}/git/ref/heads/{branch}")
            self.call("PATCH", ref, {"sha": commit, "force": True})
        except urllib.error.HTTPError as missing:
            if missing.code != 404:
                raise
            self.call("POST", f"/repos/{name}/git/refs", {"ref": f"refs/heads/{branch}", "sha": commit})
        old = base64.b64decode(self.get(f"/repos/{name}/contents/{path}?ref={commit}")["content"])
        if b"\r\n" in old:  # keep Windows line endings, or every line would look changed
            content = content.replace("\n", "\r\n")
        self.put(name, path, content, title, branch)
        open_ones = self.get(f"/repos/{name}/pulls?state=open&head={owner}:{branch}")
        if open_ones:
            self.call("PATCH", f"/repos/{name}/pulls/{open_ones[0]['number']}", {"title": title, "body": text})
            return open_ones[0]["html_url"]
        return self.call("POST", f"/repos/{name}/pulls", {"title": title, "head": branch, "base": base, "body": text})["html_url"]


def connector(service: str) -> str:
    """The gateway address of a connected service, from inside a Sprite."""
    done = subprocess.run(["sprite-env", "connectors", "find", service], capture_output=True, text=True, timeout=30)
    found = json.loads(done.stdout)
    if found.get("match") != "connected":
        raise ConnectionError(f"{service} is not connected to this Sprite: {found.get('next_step', found.get('match'))}")
    return found["connector"]["gateway_base_url"]
