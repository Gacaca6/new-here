"""One night: visit each project as if for the first time, and leave its README better."""

from __future__ import annotations

import datetime
import json
import re
import time
from dataclasses import asdict
from pathlib import Path

from . import fix, plan
from .computer import Computer
from .readme import parse
from .walk import CLEAR, HELPED, Walker

ROUNDS = 2


def visit(repo: str, commit: str, text: str, computer: Computer, model, step_limit: float = 300, say=print) -> dict:
    """Walk the README. If the newcomer needed help, fix it and prove the fix on a second clean computer."""
    readme = parse(text)
    began = time.time()
    story: dict = {"repo": repo, "commit": commit, "when": now(), "before": text, "after": None, "diff": "", "summary": "", "proof": None}
    calls = getattr(model, "calls", 0)

    say(f"{repo}: reading")
    route = plan.make(readme, model)
    story["plan"] = route.as_dict()
    story["clean_seconds"] = computer.reset()
    say(f"{repo}: following {len(route.steps)} steps")
    walk = Walker(computer, readme, route, repo, commit, model, step_limit).go()
    story["walk"] = walk.as_dict()
    story["result"] = {CLEAR: "clear", HELPED: "stuck"}.get(walk.outcome, "stopped")

    if walk.outcome == HELPED and all(g.kind in fix.FIXABLE for g in walk.gaps):
        _prove(story, text, walk, route, repo, commit, computer, model, step_limit, say)
    story["seconds"] = round(time.time() - began, 1)
    story["calls"] = getattr(model, "calls", 0) - calls
    story["models"] = sorted(set(getattr(model, "used", [])))
    say(f"{repo}: {story['result']}")
    return story


def _prove(story, text, walk, route, repo, commit, computer, model, step_limit, say) -> None:
    gaps = list(walk.gaps)
    current = text
    for round_ in range(ROUNDS):
        worked = [c for g in gaps for c in g.rescue] + [f"git clone https://github.com/{repo}.git"]
        try:
            current, summary = fix.write(parse(current), gaps, worked, model)
        except ValueError as refused:
            story["proof"] = {"passed": False, "why": f"No acceptable edit: {refused}"}
            return
        say(f"{repo}: wiping the computer and trying the corrected README")
        computer.reset()
        fresh = parse(current)
        again = Walker(computer, fresh, plan.make(fresh, model), repo, commit, None, step_limit).go()
        story.update(after=current, diff=fix.diff(text, current), summary=summary)
        story["proof"] = {"passed": again.outcome == CLEAR, "why": again.why, "round": round_ + 1, "walk": again.as_dict()}
        if again.outcome == CLEAR:
            story["result"] = "fixed"
            return
        if round_ + 1 < ROUNDS:
            computer.reset()
            more = Walker(computer, fresh, plan.make(fresh, model), repo, commit, model, step_limit).go()
            if more.outcome != HELPED:
                return
            gaps = more.gaps


def pull_request(story: dict, site: str) -> tuple[str, str]:
    gaps = story["walk"]["gaps"]
    title = f"README: {len(gaps)} place{'s' * (len(gaps) != 1)} where a newcomer gets stuck"
    rows = "\n".join(f"- **Line {g['line']}** (`{_cell(g['command'])}`): {_words(g['why'])}" for g in gaps)
    page = f"{site}#/{story['repo']}"
    return title, f"""I followed this README on a clean Ubuntu 24.04 computer, typing only what it says. I got stuck here:

{rows}

This change fixes those places. I then wiped the computer and followed the corrected README from the top. It worked without help.

[Watch both attempts]({page}) · tested at {story['commit'][:7]}

<sub>Sent by New Here, an agent that is new here every night. An AI model wrote the wording. Every command in this change ran on a clean computer first. Please read it before merging.</sub>"""


def reply(story: dict, site: str) -> str:
    page = f"{site}#/{story['repo']}"
    gaps = story["walk"]["gaps"]
    if story["result"] == "clear":
        return f"I followed your README on a clean computer and it worked the first time, without help. [See the walk]({page})."
    rows = "\n".join(f"- **Line {g['line']}** (`{_cell(g['command'])}`): {_words(g['why'])}" for g in gaps)
    end = {
        "fixed": f"I wrote a correction, wiped the computer and followed it from the top. It worked. [See it, and copy the diff]({page}).",
        "stuck": f"With help I got to the end, but I could not prove a correction, so I am not suggesting one. [See the walk]({page}).",
    }.get(story["result"], f"I could not get to the end. [See the walk]({page}).")
    return f"I followed your README on a clean computer and got stuck:\n\n{rows or '- ' + _words(story['walk']['why'])}\n\n{end}"


REPO = re.compile(r"github\.com/([\w.-]+/[\w.-]+?)(?:\.git)?(?=[/#?\s)\"'>]|$)")


def asked(issues: list[dict]) -> list[tuple[int, str]]:
    """(issue number, repository) for every open request to try a project."""
    found = []
    for issue in issues:
        match = REPO.search(issue.get("body") or "") or REPO.search(issue.get("title") or "")
        if match and "pull_request" not in issue:
            found.append((issue["number"], match.group(1)))
    return found


class Diary:
    """Everything that happened, one file per visit. The newcomer never sees it."""

    def __init__(self, folder: Path):
        self.folder = folder
        (folder / "visits").mkdir(parents=True, exist_ok=True)

    def last(self, repo: str) -> dict | None:
        file = self.folder / "latest.json"
        return json.loads(file.read_text("utf-8")).get(repo) if file.exists() else None

    def add(self, story: dict) -> str:
        name = f"{story['repo'].replace('/', '__')}--{story['when'][:16].replace(':', '')}.json"
        (self.folder / "visits" / name).write_text(json.dumps(story, ensure_ascii=False, indent=1), "utf-8")
        file = self.folder / "latest.json"
        latest = json.loads(file.read_text("utf-8")) if file.exists() else {}
        before = latest.get(story["repo"], {})
        latest[story["repo"]] = {**summary(story), "file": name, "visits": before.get("visits", 0) + 1}
        file.write_text(json.dumps(latest, ensure_ascii=False, indent=1), "utf-8")
        return name

    def update(self, story: dict) -> None:
        """Save something learned after the visit, such as the address of its pull request."""
        latest = json.loads((self.folder / "latest.json").read_text("utf-8"))
        entry = latest[story["repo"]]
        entry.update(summary(story))
        (self.folder / "visits" / entry["file"]).write_text(json.dumps(story, ensure_ascii=False, indent=1), "utf-8")
        (self.folder / "latest.json").write_text(json.dumps(latest, ensure_ascii=False, indent=1), "utf-8")

    def unsent(self, repo: str) -> dict | None:
        last = self.last(repo)
        if not last or last["result"] != "fixed" or last.get("pull_request"):
            return None
        return json.loads((self.folder / "visits" / last["file"]).read_text("utf-8"))

    def due(self, repo: str, commit: str, days: int = 7) -> bool:
        """New code, or a week without a look: things outside a project change too."""
        last = self.last(repo)
        if not last or last["commit"] != commit:
            return True
        then = datetime.datetime.fromisoformat(last["when"])
        return datetime.datetime.now(datetime.timezone.utc) - then > datetime.timedelta(days=days)


def summary(story: dict) -> dict:
    keep = ("repo", "commit", "when", "result", "seconds", "calls", "summary", "pull_request")
    return {**{k: story.get(k) for k in keep}, "promise": story["plan"]["promise"], "gaps": len(story["walk"]["gaps"]), "why": story["walk"]["why"]}


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def _cell(text: str) -> str:
    return text.replace("\n", " ").replace("`", "'")[:90]


def _words(text: str) -> str:
    """The model's sentence, unable to link, call people or break out of its line. A README could have told it to."""
    text = re.sub(r"https?://(?!localhost|127\.0\.0\.1)\S+", "(link removed)", " ".join(text.split()))
    text = re.sub(r"([\[\]<>!*_#|])", r"\\\1", text)
    return re.sub(r"@(?=\w)", "@\u200b", text)


__all__ = ["visit", "Diary", "asked", "pull_request", "reply", "asdict"]
