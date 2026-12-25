"""The skills as the real installer copies them. Needs Node 22.20 or newer and the network."""

import os
import pathlib
import subprocess
import tempfile
import unittest

from project import ROOT

# Pinned, so a new release of the installer cannot fail an unrelated pull request.
INSTALLER = "skills@1.12.2"


def files(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


class TheInstaller(unittest.TestCase):
    def test_every_skill_arrives_byte_for_byte(self):
        """Intent: npx skills installs every folder in skills/ whole, so one it cannot read is refused."""
        with tempfile.TemporaryDirectory() as temp:
            temp = pathlib.Path(temp)
            project = temp / "project"
            project.mkdir()
            # Nothing else is passed on: a coding agent's variables change what the installer does.
            env = {
                "PATH": os.environ["PATH"],
                "HOME": str(temp / "home"),
                "npm_config_cache": str(temp / "npm"),
                "DISABLE_TELEMETRY": "1",
                "DO_NOT_TRACK": "1",
            }
            done = subprocess.run(
                ["npx", "--yes", INSTALLER, "add", str(ROOT), "-a", "claude-code", "-y"],
                cwd=project, env=env, capture_output=True, text=True, timeout=240,
            )
            said = done.stdout + done.stderr
            self.assertEqual(done.returncode, 0, said)
            source = files(ROOT / "skills")
            installed = files(project / ".claude" / "skills")
            self.assertEqual(sorted(installed), sorted(source), said)
            self.assertEqual([name for name in source if installed[name] != source[name]], [], said)


if __name__ == "__main__":
    unittest.main()
