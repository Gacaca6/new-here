"""python -m newhere night            visit every project that is due
python -m newhere visit OWNER/REPO  visit one project now and keep the result
python -m newhere walk README.md OWNER/REPO   try a README file from this folder"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.error
from pathlib import Path

from .computer import Newcomer
from .github import GitHub, connector
from .model import Model, OutOfCalls
from .night import Diary, asked, pull_request, reply, visit

ROOT = Path(__file__).resolve().parent.parent
HOME = Path(os.environ.get("NEWHERE_HOME", ROOT / "docs" / "data"))
PRIVATE = Path(os.environ.get("NEWHERE_PRIVATE", Path.home() / ".newhere"))


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in {"night", "visit", "walk"}:
        print(__doc__)
        return 2
    PRIVATE.mkdir(parents=True, exist_ok=True)
    settings = json.loads((ROOT / "projects.json").read_text("utf-8"))
    hub, model, computer, diary = GitHub(connector("github")), Model(connector("openrouter") + "/v1", PRIVATE), Newcomer(), Diary(HOME)
    try:
        if argv[0] == "night":
            return night(settings, hub, model, computer, diary)
        repo = argv[-1]
        info = _allowed(hub.repo(repo), settings)
        commit = hub.head(repo, info["default_branch"])
        text = Path(argv[1]).read_text("utf-8") if argv[0] == "walk" else hub.readme(repo, commit)[1]
        story = visit(repo, commit, text, computer, model)
        diary.add(story)
        return 0
    finally:
        computer.sleep()


def night(settings: dict, hub: GitHub, model: Model, computer: Newcomer, diary: Diary) -> int:
    jobs = [(None, repo) for repo in settings["mine"]] + _requests(settings, hub)
    for issue, repo in jobs:
        subprocess.run(["sprite-env", "keep-awake", "--for", "1h"], capture_output=True)
        try:
            info = _allowed(hub.repo(repo), settings)
            branch = info["default_branch"]
            commit = hub.head(repo, branch)
            path, text = hub.readme(repo, commit)
            if issue is None and not diary.due(repo, commit):
                story = diary.unsent(repo)  # proven earlier, but the pull request did not get out
                if not story:
                    continue
            else:
                story = visit(repo, commit, text, computer, model)
                diary.add(story)
            if story["result"] == "fixed" and issue is None:
                title, body = pull_request(story, settings["site"])
                story["pull_request"] = hub.suggest(repo, branch, commit, path, story["after"], title, body)
                diary.update(story)
            if issue is not None:
                _answer(settings, hub, issue, reply(story, settings["site"]))
        except OutOfCalls as tired:
            print(tired)
            break
        except (ConnectionError, ValueError, urllib.error.URLError, subprocess.TimeoutExpired) as problem:
            print(f"{repo}: {type(problem).__name__}: {problem}")
            if issue is not None and isinstance(problem, ValueError):
                _answer(settings, hub, issue, f"I could not try this one. {problem}")
    publish(settings, hub, diary)
    return 0


def _allowed(info: dict, settings: dict) -> dict:
    """The GitHub connection can see private projects. Refuse them here, because the diary is public."""
    if info["private"] or info["size"] > settings["largest_mb"] * 1024:
        raise ValueError("I only visit public projects of a moderate size.")
    return info


def _requests(settings: dict, hub: GitHub) -> list[tuple[int, str]]:
    issues = hub.get(f"/repos/{settings['home']}/issues?state=open&labels=try-mine&sort=created&direction=asc&per_page=20")
    return asked(issues)[: settings["requests_a_night"]]


def _answer(settings: dict, hub: GitHub, issue: int, text: str) -> None:
    hub.call("POST", f"/repos/{settings['home']}/issues/{issue}/comments", {"body": text})
    hub.call("PATCH", f"/repos/{settings['home']}/issues/{issue}", {"state": "closed"})


def publish(settings: dict, hub: GitHub, diary: Diary) -> None:
    """Copy tonight's diary to the public page, which GitHub serves even while this Sprite sleeps."""
    latest = json.loads((diary.folder / "latest.json").read_text("utf-8"))
    sent = PRIVATE / "published.json"
    done = json.loads(sent.read_text()) if sent.exists() else []
    for item in latest.values():
        if item["file"] not in done:
            hub.put(settings["home"], f"docs/data/visits/{item['file']}", (diary.folder / "visits" / item["file"]).read_text("utf-8"), f"Visit to {item['repo']}", "main")
            done.append(item["file"])
    hub.put(settings["home"], "docs/data/latest.json", json.dumps(latest, ensure_ascii=False, indent=1), "Tonight's diary", "main")
    sent.write_text(json.dumps(done))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
