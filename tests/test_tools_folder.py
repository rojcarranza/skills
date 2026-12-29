"""The scripts that keep a download, with a backslash in the path of the folder they keep it in.

Intent: on Windows a person gives that folder as Windows writes it, such as C:\\Users\\me\\tools, and a good download is
then accepted. For a file whose name holds a backslash, sha256sum puts one before the hash too, so each script once
refused its own download as a wrong one. No test had such a folder, and no download ran on Windows.
"""

import pathlib
import subprocess
import sys
import tempfile
import unittest

from project import ENV, ROOT, Project, documents

SKILLS = ROOT / "skills"
RULES = """| Rule | In plain words | Tool | Covers | Checked |
|---|---|---|---|---|
| R2 | An order ships only after it is paid. | TLA+ | bin/ship.sh | - |
"""


def order(skill, listed):
    """The skill's own example of a TLA+ rule, in a project that lists it."""
    specs = {f"proofs/tla/{file.name}": file.read_text(encoding="utf-8") for file in (SKILLS / skill / "assets/proofs/tla").iterdir()}
    return {**listed, **specs, "proofs/cases/R2.sh": "exit 0\n"}


class ABackslashInThePath(unittest.TestCase):
    def accepts(self, setting, script, args, files, download, words):
        """The folder is new, so the script downloads, and the one file it keeps there shows that it took it."""
        with self.subTest(setting), tempfile.TemporaryDirectory() as temp, Project(files) as project:
            # Elsewhere a backslash is a letter like any other, so it is in the folder's own name.
            folder = pathlib.Path(temp) / ("tools" if sys.platform == "win32" else "my\\tools")
            self.assertIn("\\", str(folder))
            env = {name: text for name, text in ENV.items() if name not in ("VERIFY_TOOLS", "NEW_PROJECT_TOOLS", "ONBOARD_CACHE")}
            done = subprocess.run(["sh", (SKILLS / script).as_posix(), *args], cwd=project.path,
                                  env={**env, setting: str(folder)}, capture_output=True, text=True)
            said = done.stdout + done.stderr
            self.assertEqual(done.returncode, 0, said)
            self.assertIn(words, said)
            self.assertEqual([file.name for file in folder.rglob("*") if file.is_file()], [download], said)

    def test_check_sh_of_verify_code(self):
        files = order("verify-code", {"proofs/RULES.md": RULES})
        for setting in ("VERIFY_TOOLS", "XDG_CACHE_HOME"):
            self.accepts(setting, "verify-code/scripts/check.sh", ["R2"], files, "tla2tools-1.7.4.jar", "ok       R2   TLA+")

    def test_proofs_sh_of_new_project(self):
        files = order("new-project", documents())
        for setting in ("NEW_PROJECT_TOOLS", "XDG_CACHE_HOME"):
            self.accepts(setting, "new-project/scripts/proofs.sh", ["R2"], files, "tla2tools-1.7.4.jar", "ok       R2   TLA+")

    def test_book_sh_of_onboard(self):
        files = {"README.md": "# Shop\n"}
        for setting in ("ONBOARD_CACHE", "XDG_CACHE_HOME"):
            self.accepts(setting, "onboard/scripts/book.sh", ["start", "The shop"], files, "mermaid-11.17.2.min.js", "made onboard-book")


if __name__ == "__main__":
    unittest.main()
