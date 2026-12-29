"""The command SKILL.md gives an agent whose shell is PowerShell, run in PowerShell.

Intent: on Windows with Git for Windows, an agent whose shell is PowerShell, such as Copilot in VS Code, starts
verify-code's check on the first try. The tests ran on Linux and macOS alone, so none saw that `sh` is missing there.
"""

import os
import pathlib
import re
import shutil
import subprocess
import sys
import unittest

from project import ENV, ROOT, Project

SKILL = ROOT / "skills" / "verify-code"
RULES = """| Rule | In plain words | Tool | Covers | Checked |
|---|---|---|---|---|
| R1 | The shop has a name. | Test | name.txt | - |
| R2 | The shop has a price list. | Test | prices.txt | - |
"""


@unittest.skipUnless(sys.platform == "win32", "needs Windows")
class FromPowerShell(unittest.TestCase):
    def given(self):
        """The commands SKILL.md gives for PowerShell, for this copy of the skill."""
        blocks = re.findall(r"^```powershell\n(.*?)^```", (SKILL / "SKILL.md").read_text(encoding="utf-8"), re.M | re.S)
        self.assertEqual(len(blocks), 1, "SKILL.md gives PowerShell one block of commands")
        return blocks[0].replace("<skill folder>", str(SKILL))

    def test_the_command_of_the_skill_checks_the_rule_it_names(self):
        files = {"proofs/RULES.md": RULES, "name.txt": "Shop\n", "proofs/cases/R1.sh": "exit 1\n"}
        # Git for Windows puts only its cmd folder on PATH. GitHub's Windows computers also have the folders of its sh.
        path = os.pathsep.join(p for p in ENV["PATH"].split(os.pathsep) if not (pathlib.Path(p) / "sh.exe").exists())
        self.assertIsNone(shutil.which("sh", path=path))
        # pwsh is PowerShell 7, which a person installs. Every Windows has the other, version 5.1.
        for shell in ("powershell", *filter(shutil.which, ["pwsh"])):
            for case, code, line in (("test -s prices.txt\n", 0, "ok       R2   Test"), ("exit 1\n", 1, "REFUSED  R2   Test")):
                with self.subTest(shell=shell, case=case), Project({**files, "prices.txt": "1\n", "proofs/cases/R2.sh": case}) as project:
                    done = subprocess.run(
                        [shell, "-NoProfile", "-Command", self.given() + "\nexit $LASTEXITCODE"],
                        cwd=project.path, env={**ENV, "PATH": path}, capture_output=True, text=True,
                    )
                    said = done.stdout + done.stderr
                    self.assertEqual(done.returncode, code, said)
                    self.assertIn(line, said)
                    self.assertNotIn("R1", said)


if __name__ == "__main__":
    unittest.main()
