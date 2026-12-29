"""Real commands in a real terminal. NEWHERE_COMPUTER=sprite runs the same tests on the forgetful Sprite."""

import os
import shutil
import unittest

from helpers import Scripted
from newhere.computer import Newcomer, Scratch
from newhere.night import visit
from newhere.plan import check
from newhere.readme import parse
from newhere.walk import Walker

SPRITE = os.environ.get("NEWHERE_COMPUTER") == "sprite"


def steps(*pairs, **more):
    return {"promise": "It works", "starts_with_code": False, "needs": [], "steps": [{"use": use, "kind": kind, **more} for use, kind in pairs]}


@unittest.skipUnless(SPRITE or (os.name == "posix" and shutil.which("setsid") and os.path.exists("/proc/net/tcp")), "needs Linux")
class Walking(unittest.TestCase):
    def setUp(self):
        self.computer = Newcomer() if SPRITE else Scratch()
        self.computer.reset()

    def tearDown(self):
        if not SPRITE:
            self.computer.close()

    def walk(self, text, answer, *advice, limit=20):
        readme = parse(text)
        model = Scripted(*advice) if advice else None
        return Walker(self.computer, readme, check(answer, readme), "a/b", "", model, limit).go()

    def test_one_terminal_keeps_its_folder_and_variables(self):
        walk = self.walk("```sh\nmkdir x && cd x\nexport HI=there\necho $HI > f\ntest -f ~/x/f && grep there f\n```", steps(*[(f"C{n}", "run") for n in range(1, 5)]))
        self.assertEqual((walk.outcome, walk.gaps), ("clear", []))

    def test_nothing_is_remembered_after_a_reset(self):
        self.computer.type("echo hello > ~/diary")
        self.computer.reset()
        self.assertNotEqual(self.computer.type("cat ~/diary").code, 0)

    def test_without_help_the_first_failure_stops_the_walk(self):
        walk = self.walk("```sh\ncat settings\necho after\n```", steps(("C1", "run"), ("C2", "run")))
        self.assertEqual((walk.outcome, len(walk.events)), ("stopped", 1))

    def test_a_rescue_that_works_is_a_gap(self):
        walk = self.walk("```sh\ncat settings\n```", steps(("C1", "run")), {"why": "No file", "kind": "missing_step", "commands": ["echo a > settings"], "instead": False})
        self.assertEqual((walk.outcome, walk.gaps[0].solved, walk.gaps[0].line), ("helped", True, 2))

    def test_rescues_that_do_not_work_are_not_believed(self):
        bad = {"why": "?", "kind": "missing_step", "commands": ["true"], "instead": False}
        walk = self.walk("```sh\ncat settings\n```", steps(("C1", "run")), bad, bad, bad)
        self.assertEqual((walk.outcome, walk.gaps[0].solved), ("stopped", False))

    def test_a_command_that_never_ends_is_stopped(self):
        walk = self.walk("```sh\nsleep 600\n```", steps(("C1", "run")), limit=3)
        self.assertEqual(walk.outcome, "stopped")
        self.assertEqual(self.computer.type("echo ok").output, "ok")

    def test_a_server_on_the_wrong_address(self):
        text = "```sh\npython3 -m http.server 8123\n```\nOpen http://localhost:3999"
        if SPRITE:
            self.computer.type("sudo apt-get update -qq && sudo apt-get install -y -qq python3", 120)
        walk = self.walk(text, steps(("C1", "serve"), address="http://localhost:3999"))
        self.assertEqual((walk.gaps[0].kind, walk.page["address"]), ("wrong_address", "http://localhost:8123"))

    def test_a_block_saved_to_a_file(self):
        text = "Save as `conf/a.txt`:\n```ini\nit's = \"$fine\"\n```\n```sh\ngrep fine conf/a.txt\n```"
        plan = steps(("B1", "write"), ("C1", "run"))
        plan["steps"][0]["file"] = "conf/a.txt"
        self.assertEqual(self.walk(text, plan).outcome, "clear")

    def test_a_whole_visit_ends_with_a_proven_fix(self):
        text = "# T\n\n```sh\ncat settings\n```\n"
        advice = {"why": "The file has to be made first.", "kind": "missing_step", "commands": ["echo a > settings"], "instead": False}
        edit = {"edits": [{"after": 3, "text": "echo a > settings"}], "summary": "Makes the file first."}
        model = Scripted(steps(("C1", "run")), advice, {"edits": [{"after": 3, "text": "touch settings"}]}, edit, steps(("C1", "run"), ("C2", "run")))
        story = visit("a/b", "", text, self.computer, model, 20, say=lambda _: None)
        self.assertEqual((story["result"], story["proof"]["passed"]), ("fixed", True))
        self.assertIn("never ran", model.refused[0])


if __name__ == "__main__":
    unittest.main()
