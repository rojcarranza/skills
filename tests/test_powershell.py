"""The commands the skills give an agent whose shell is PowerShell, run in PowerShell.

Intent: on Windows with Git for Windows, an agent whose shell is PowerShell, such as Copilot in VS Code, starts
verify-code's check and onboard's book script on the first try. The tests ran on Linux and macOS alone, so none saw
that `sh` is missing there.
"""

import os
import pathlib
import re
import shutil
import subprocess
import sys
import unittest

from project import ENV, ROOT, Project
from test_onboard import README, Book, chapter, passage, quote

RULES = """| Rule | In plain words | Tool | Covers | Checked |
|---|---|---|---|---|
| R1 | The shop has a name. | Test | name.txt | - |
| R2 | The shop has a price list. | Test | prices.txt | - |
"""


@unittest.skipUnless(sys.platform == "win32", "needs Windows")
class FromPowerShell(unittest.TestCase):
    # pwsh is PowerShell 7, which a person installs. Every Windows has the other, version 5.1.
    SHELLS = ("powershell", *filter(shutil.which, ["pwsh"]))

    def given(self, skill, folder):
        """The command a skill's SKILL.md gives for PowerShell, for this copy of the skill."""
        home = ROOT / "skills" / skill
        blocks = re.findall(r"^```powershell\n(.*?)^```", (home / "SKILL.md").read_text(encoding="utf-8"), re.M | re.S)
        self.assertEqual(len(blocks), 1, "SKILL.md gives PowerShell one block of commands")
        return blocks[0].replace(folder, str(home))

    def said(self, shell, command, project, code, **env):
        """What the command prints in a project, once it ended with this exit code."""
        # Git for Windows puts only its cmd folder on PATH. GitHub's Windows computers also have the folders of its sh.
        path = os.pathsep.join(p for p in ENV["PATH"].split(os.pathsep) if not (pathlib.Path(p) / "sh.exe").exists())
        self.assertIsNone(shutil.which("sh", path=path))
        done = subprocess.run(
            [shell, "-NoProfile", "-Command", command + "\nexit $LASTEXITCODE"],
            cwd=project.path, env={**ENV, "PATH": path, **env}, capture_output=True, text=True,
        )
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        return done.stdout + done.stderr

    def test_the_command_of_verify_code_checks_the_rule_it_names(self):
        command = self.given("verify-code", "<skill folder>")
        files = {"proofs/RULES.md": RULES, "name.txt": "Shop\n", "proofs/cases/R1.sh": "exit 1\n"}
        for shell in self.SHELLS:
            for case, code, line in (("test -s prices.txt\n", 0, "ok       R2   Test"), ("exit 1\n", 1, "REFUSED  R2   Test")):
                with self.subTest(shell=shell, case=case), Project({**files, "prices.txt": "1\n", "proofs/cases/R2.sh": case}) as project:
                    said = self.said(shell, command, project, code)
                    self.assertIn(line, said)
                    self.assertNotIn("R1", said)

    def test_the_command_of_onboard_makes_a_book_and_builds_it(self):
        start = self.given("onboard", "<this skill's folder>").replace("<title>", "The baker's shop")
        build = start.replace('start "The baker\'s shop"', "build")
        self.assertNotEqual(build, start)
        for shell in self.SHELLS:
            with self.subTest(shell=shell), Book({"README.md": README}) as book:
                cache = {"ONBOARD_CACHE": str(book.cache)}
                self.said(shell, start, book, 0, **cache)
                book.chapters(shop=chapter("shop", passage("shop-what", "README.md:3", quote("README.md:3"))))
                self.assertIn("1 passages, 0 out of date", self.said(shell, build, book, 0, **cache))
                page = (book.path / "onboard-book" / "index.html").read_text(encoding="utf-8")
                self.assertIn("<title>The baker's shop</title>", page)
                self.assertIn('<pre data-quote="README.md:3">A web shop for one bakery.</pre>', page)


if __name__ == "__main__":
    unittest.main()
