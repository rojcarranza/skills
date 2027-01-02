"""A stopped proof check in Git Bash on Windows, run with the real scripts.

Intent: a stopped check ends the programs it started there too. Git Bash has no ps that takes the options the script
uses, so the check listed nothing and they ran on. The other tests of the stop need a system that Windows is not.
"""

import pathlib
import subprocess
import sys
import tempfile
import time
import unittest

from project import CHECK, ENV, SKILL, Project, documents

# Writes to a file of its own every tenth of a second, for half a minute at most, so that a file that still grows
# shows a program that still runs.
BEAT = 'beat() { i=0; while [ $i -lt 150 ]; do echo >>"$BEATS/$1"; sleep 0.1; i=$((i + 1)); done; }\n'
# A Windows program, as java is, which starts another of its own, which starts a shell of Git Bash.
WINDOWS_PROGRAM = """import os, subprocess, sys, time
depth = int(sys.argv[1])
if depth: subprocess.Popen([sys.executable, __file__, str(depth - 1)])
else: subprocess.Popen(["sh", os.environ["BEATS"] + "/../shell.sh"])
for _ in range(300):
    with open(os.environ["BEATS"] + "/windows" + str(depth), "a") as beats: beats.write(".")
    time.sleep(0.1)
"""
# It starts the Windows program, and a shell of Git Bash that takes no signal and starts another.
CASES = BEAT + '"$PYTHON" "$BEATS/../program.py" 1 &\n(trap "" HUP INT TERM; beat deaf & (beat child))\n'
PROGRAMS = ["child", "deaf", "forked", "shell", "windows0", "windows1"]
# Only a shell of Git Bash can send one of these signals.
DRIVER = """sh scripts/proofs.sh R2 >"$BEATS/../said" 2>&1 &
check=$!
tries=0
until [ "$(ls "$BEATS" | wc -l)" -ge 6 ]; do tries=$((tries + 1)); [ $tries -lt 600 ] || break; sleep 0.1; done
kill -s "$1" $check
wait $check
"""


@unittest.skipUnless(sys.platform == "win32", "needs Git Bash on Windows")
class TheStopOnWindows(unittest.TestCase):
    def test_a_stopped_check_leaves_nothing_running(self):
        for signal in ("HUP", "TERM"):
            specs = {f"proofs/tla/{file.name}": file.read_text(encoding="utf-8") for file in (SKILL / "assets/proofs/tla").iterdir()}
            files = {**documents(), **CHECK, **specs, "proofs/cases/R2.sh": CASES}
            with self.subTest(signal), tempfile.TemporaryDirectory() as temp, Project(files) as project:
                folder = pathlib.Path(temp)
                for name in ("beats", "tools", "stub", "temporary"):
                    (folder / name).mkdir()
                # The check never starts TLC here, so neither Java nor its download is needed.
                (folder / "tools" / "tla2tools-1.7.4.jar").write_bytes(b"")
                quick = ('#!/bin/sh\ncase "$*" in *run.cfg*) ;; *) exit 0 ;; esac\n'
                         'if grep -q "AskPayment = FALSE" run.cfg; then sed -n "s/^INVARIANT \\(.*\\)/Error: Invariant \\1 is violated./p" run.cfg; exit 12; fi\n'
                         "echo 'Model checking completed. No error has been found.'\n"
                         "echo '9 distinct states found, 0 states left on queue.'\n")
                (folder / "stub" / "java").write_bytes(quick.encode())
                (folder / "program.py").write_bytes(WINDOWS_PROGRAM.encode())
                (folder / "shell.sh").write_bytes((BEAT + "trap '' HUP INT TERM\nbeat shell &\n(beat forked)\n").encode())
                env = {**ENV, "CI": "", "BEATS": (folder / "beats").as_posix(), "PYTHON": pathlib.Path(sys.executable).as_posix(),
                       "NEW_PROJECT_TOOLS": str(folder / "tools"), "TMPDIR": (folder / "temporary").as_posix(),
                       "PATH": f"{folder / 'stub'};{ENV['PATH']}"}
                done = subprocess.run(["sh", "-c", DRIVER, "sh", signal], cwd=project.path, env=env, timeout=300)
                said = (folder / "said").read_text(errors="replace")
                beats = lambda: {file.name: file.stat().st_size for file in (folder / "beats").iterdir()}
                # A program that was just ended can still be on its way out.
                time.sleep(2)
                before = beats()
                time.sleep(3)
                after = beats()
                self.assertEqual(sorted(before), PROGRAMS, said)
                self.assertEqual((done.returncode, [name for name in after if after[name] != before[name]]), (2, []), said)
                self.assertEqual(list((folder / "temporary").iterdir()), [], said)


if __name__ == "__main__":
    unittest.main()
