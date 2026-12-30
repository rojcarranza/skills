"""scripts/mac-check.sh and scripts/test-job.sh: whose code an own Mac runs before a merge, and what it records.

Intent: the owner chose to run the Mac check on their own Macs before a merge, only for commits on a branch of the
project itself. The record it leaves must say what happened. The tools here are stand-ins, and so is the answer that
this is a Mac, so these tests show nothing about the skills on macOS.
"""

import concurrent.futures
import contextlib
import itertools
import json
import os
import pathlib
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

from project import ENV, ROOT

ADDRESS = "https://github.com/rojcarranza/skills"
TOOLS = ("python3", "node", "npx", "java")
# Ends itself, should a stop not reach it.
LIFE = 60


def program(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\n{text}\n")
    path.chmod(0o755)


class Mac:
    """A clone of a project that has main and one branch. Its job notes what it was given, and ends with `code`."""

    def __init__(self):
        self.temp = tempfile.TemporaryDirectory(prefix="mac-check-")
        self.path = pathlib.Path(self.temp.name)
        self.repo, self.project = self.path / "repo", self.path / "project.git"
        for tool in TOOLS:
            program(self.path / "tools" / tool, f'echo "{tool} $*" >>"{self.path}/started"')
        program(self.path / "tools" / "uname", "case $1 in -m) echo arm64 ;; *) echo Darwin ;; esac")
        program(self.path / "tools" / "sw_vers", "echo 27.3")
        program(self.path / "tools" / "not-needed", "")
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("init", "-q", "--bare", "-b", "main", str(self.project))
        self.git("config", f"url.{self.project}.insteadOf", ADDRESS)
        self.job("exit 0")
        self.commit("main")
        self.git("push", "-q", ADDRESS, "main")
        self.git("switch", "-q", "-c", "change")
        self.commit("change")
        self.git("push", "-q", ADDRESS, "change")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        # Without its folder a test file still to come cannot start.
        self.temp.cleanup()
        for pid in self.left():
            with contextlib.suppress(OSError):
                os.kill(pid, signal.SIGKILL)

    def left(self):
        """The programs of this folder's test files that still run."""
        listed = subprocess.run(["ps", "-A", "-o", "pid=,args="], capture_output=True, text=True, check=True).stdout
        return [int(line.split()[0]) for line in listed.splitlines() if f"sleep({LIFE})" in line and str(self.path) in line]

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.repo, env=ENV, check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, name, text=""):
        (self.repo / name).write_text(text or name)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", name)
        return self.git("rev-parse", "HEAD")

    def job(self, end):
        program(self.repo / "scripts" / "test-job.sh", f'{{ ls; env; command -v not-needed; }} >"{self.path}/ran"\n{end}')

    def push(self, end):
        """The change with a job that ends so."""
        self.job(end)
        self.commit("job", end)
        self.git("push", "-q", ADDRESS, "change")

    def start(self, *args, **env):
        for name in ("ran", "started"):
            (self.path / name).unlink(missing_ok=True)
        (self.path / "tmp").mkdir(exist_ok=True)
        # Set by the check itself when it runs these tests.
        own = {name: text for name, text in ENV.items() if name not in ("NEW_PROJECT_TOOLS", "VERIFY_TOOLS")}
        env = {
            **own, "PATH": f"{self.path}/tools:/usr/bin:/bin", "TMPDIR": f"{self.path}/tmp", "TOKEN": "a secret",
            "CHROME": "/bin/sh", **env,
        }
        return subprocess.Popen(["bash", str(ROOT / "scripts" / "mac-check.sh"), *args], cwd=self.repo, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                # A shell that runs these tests in the background has them ignore Ctrl-C.
                                preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))

    def check(self, *args, **env):
        """The exit code, what it recorded and why it could not run."""
        run = self.start(*args, **env)
        said, why = run.communicate(timeout=LIFE)
        return run.returncode, said, why

    def ran(self):
        file = self.path / "ran"
        return file.read_text() if file.exists() else None


class WhatAnOwnMacRuns(unittest.TestCase):
    def refused(self, mac, why, *args, **env):
        code, said, reason = mac.check(*args, **env)
        self.assertEqual((code, said), (2, ""), reason)
        self.assertIn(why, reason)
        self.assertIsNone(mac.ran(), "the commit's code ran")
        self.assertEqual(list((mac.path / "tmp").iterdir()), [])

    def test_only_a_commit_on_a_branch_of_the_project_runs(self):
        """Every place a commit of the clone can be in: on a branch's tip, below it, or on none, whatever the
        clone calls origin and whatever it fetched into refs/remotes/origin."""
        with Mac() as mac:
            tip, below = mac.git("rev-parse", "change"), mac.git("rev-parse", "main")
            mac.git("switch", "-q", "-c", "elsewhere")
            stranger = mac.commit("stranger")
            mac.git("push", "-q", ADDRESS, "elsewhere:refs/pull/5/head", "elsewhere:refs/tags/v1")
            fork = mac.path / "fork.git"
            mac.git("init", "-q", "--bare", str(fork))
            mac.git("push", "-q", str(fork), "elsewhere")
            for origin in (mac.project, fork):
                for fetched in ("+refs/heads/*:refs/remotes/origin/*", "+refs/pull/*/head:refs/remotes/origin/pr/*"):
                    mac.git("config", "remote.origin.url", str(origin))
                    mac.git("config", "remote.origin.fetch", fetched)
                    mac.git("fetch", "-q", "origin")
                    mac.git("update-ref", "refs/remotes/origin/elsewhere", stranger)
                    for commit in (tip, below):
                        with self.subTest(origin=origin.name, fetched=fetched, commit=commit):
                            code, said, why = mac.check(commit)
                            self.assertEqual(code, 0, why)
                            self.assertIn(f"/statuses/{commit} ", said)
                    with self.subTest(origin=origin.name, fetched=fetched, commit="stranger"):
                        self.refused(mac, f"{stranger} is on no branch of {ADDRESS}", stranger)
                        self.refused(mac, f"{stranger} is on no branch of {ADDRESS}")

    def test_it_tests_the_change_merged_into_main(self):
        with Mac() as mac:
            mac.git("switch", "-q", "main")
            mac.commit("later")
            mac.git("push", "-q", ADDRESS, "main")
            code, _, why = mac.check("change")
            self.assertEqual(code, 0, why)
            self.assertLessEqual({"change", "later"}, set(mac.ran().split("\n")))
            mac.commit("change", "another text")
            mac.git("push", "-q", ADDRESS, "main")
            self.refused(mac, "does not merge cleanly into main", "change")
            self.assertEqual(len(mac.git("worktree", "list").splitlines()), 1)

    def test_the_tests_get_nothing_of_the_persons_own(self):
        with Mac() as mac:
            code, _, why = mac.check()
            self.assertEqual(code, 0, why)
            given = dict(line.split("=", 1) for line in mac.ran().splitlines() if re.match(r"\w+=", line))
            self.assertNotIn("TOKEN", given)
            self.assertNotIn("not-needed", mac.ran())
            self.assertTrue(given["HOME"].startswith(f"{mac.path}/tmp/"), given["HOME"])
            self.assertEqual(given["NEW_PROJECT_TOOLS"], f"{ENV['HOME']}/.cache/new-project")
            self.assertEqual(list((mac.path / "tmp").iterdir()), [])

    def test_each_program_keeps_to_the_processors_it_may_use(self):
        """Intent: the owner's Mac keeps room for other work."""
        with Mac() as mac:
            mac.push(f'{{ java -jar x; getconf _NPROCESSORS_ONLN; echo "Lean $LEAN_NUM_THREADS"; }} >>"{mac.path}/started"')
            for given, used in (({}, 4), ({"MAC_CHECK_PROCESSORS": "6"}, 6)):
                code, _, why = mac.check(**given)
                self.assertEqual(code, 0, why)
                self.assertEqual((mac.path / "started").read_text().splitlines()[-3:],
                                 [f"java -XX:ActiveProcessorCount={used} -jar x", str(used), f"Lean {used}"])

    def test_what_it_cannot_run_leaves_nothing_to_record(self):
        with Mac() as mac:
            tools = mac.path / "tools"
            self.refused(mac, "no commit named nothing", "nothing")
            for number in ("0", "-2", "four"):
                self.refused(mac, "not a number of processors", MAC_CHECK_PROCESSORS=number)
            self.refused(mac, "no Chrome at /nowhere", CHROME="/nowhere")
            for tool, text, why in (
                ("uname", "echo Linux", "this is not a Mac"),
                ("java", "exit 1", "tools/java does not run"),
                ("node", "exit 1", "is not Node 22.20 or newer"),
            ):
                kept = (tools / tool).read_text()
                (tools / tool).write_text(f"#!/bin/sh\n{text}\n")
                self.refused(mac, why)
                (tools / tool).write_text(kept)
            # Only the shell's own folders, so that no such tool of this computer is found.
            least = mac.path / "least"
            least.mkdir()
            for name in ("git", "env", "bash"):
                (least / name).symlink_to(shutil.which(name))
            for tool in TOOLS:
                (tools / tool).rename(mac.path / tool)
                self.refused(mac, f"{tool} is not on PATH", PATH=f"{tools}:{least}")
                (mac.path / tool).rename(tools / tool)
            # Lists the branches, and fails to fetch them.
            program(tools / "git", f'[ "$1" != fetch ] || exit 1\nexec {shutil.which("git")} "$@"')
            self.refused(mac, f"could not fetch {ADDRESS}")
            (tools / "git").unlink()
            mac.project.rename(mac.path / "gone")
            self.refused(mac, f"could not list the branches of {ADDRESS}")


class WhatItRecords(unittest.TestCase):
    def test_success_only_when_the_job_passed(self):
        with Mac() as mac:
            for end, code, state, word in (("exit 0", 0, "success", "Passed"), ("exit 1", 1, "failure", "Failed"),
                                           ("exit 127", 1, "failure", "Failed")):
                mac.push(end)
                got, said, why = mac.check()
                self.assertEqual(got, code, why)
                record = json.loads(re.search(r"echo '(.*)' \| gh api repos/rojcarranza/skills/statuses/(\S+) ", said)[1])
                main = mac.git("rev-parse", "main")[:7]
                self.assertEqual(record, {"state": state, "context": "test (own Mac)",
                                          "description": f"{word} on macOS 27.3 arm64, merged into main {main}"})
            for name in ("KILL", "INT"):
                mac.push(f"kill -{name} $$")
                code, said, why = mac.check()
                self.assertEqual((code, said), (2, ""), why)
                self.assertIn("the run was stopped", why)

    def test_a_stop_records_nothing_and_ends_what_the_tests_started(self):
        with Mac() as mac:
            shutil.copy(ROOT / "scripts" / "test-job.sh", mac.repo / "scripts")
            # Each test file starts a program, as the real ones do.
            (mac.path / "tools" / "python3").write_text(
                f'#!/bin/sh\n{sys.executable} -c "import time; time.sleep({LIFE})" {mac.path} &\n'
                f'echo started >>"{mac.path}/started"\nwait\n')
            mac.commit("job")
            mac.git("push", "-q", ADDRESS, "change")

            for stop in (signal.SIGTERM, signal.SIGINT):
                run = mac.start()
                end = time.monotonic() + LIFE
                while len(mac.left()) < 3 and time.monotonic() < end:
                    time.sleep(0.05)
                self.assertEqual(len(mac.left()), 3)
                run.send_signal(stop)
                said, why = run.communicate(timeout=LIFE / 2)
                self.assertEqual((run.returncode, said), (2, ""), why)
                self.assertIn("the run was stopped", why)
                # Well before the programs end by themselves.
                end = time.monotonic() + LIFE / 4
                while mac.left() and time.monotonic() < end:
                    time.sleep(0.05)
                self.assertEqual(mac.left(), [])


class TheJob(unittest.TestCase):
    # test_powershell.py runs on Windows alone.
    FILES = sorted({file.stem for file in (ROOT / "tests").glob("test_*.py")} - {"test_powershell"})

    def job(self, failing):
        with tempfile.TemporaryDirectory(prefix="test-job-") as temp:
            program(pathlib.Path(temp) / "python3",
                    f'for file; do :; done\necho "$file" >>"{temp}/ran"\n'
                    f'case " {" ".join(failing)} " in *" ${{file%.py}} "*) exit 1 ;; esac')
            done = subprocess.run(["bash", str(ROOT / "scripts" / "test-job.sh")], capture_output=True, text=True,
                                  env={**ENV, "PATH": f"{temp}{os.pathsep}{ENV['PATH']}", "TMPDIR": temp})
            ran = sorted(line.removesuffix(".py") for line in (pathlib.Path(temp) / "ran").read_text().split())
            return failing, done.returncode, ran, done.stdout

    def test_it_passes_only_when_every_file_passed(self):
        """Bounded: every set of up to two failing files, and all of them. Each file runs once, whatever failed."""
        sets = [set(some) for size in range(3) for some in itertools.combinations(self.FILES, size)] + [set(self.FILES)]
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            for failing, code, ran, said in pool.map(self.job, sets):
                self.assertEqual(ran, self.FILES)
                self.assertEqual(code, 1 if failing else 0, said)
                self.assertEqual(set(re.findall(r"^== (\w+)\.py: FAILED$", said, re.M)), failing)

    def test_a_stop_is_no_failed_test(self):
        """Intent: 128 or less would be recorded as a failure, also when only the job was stopped."""
        with tempfile.TemporaryDirectory(prefix="test-job-") as temp:
            started = pathlib.Path(temp) / "started"
            program(pathlib.Path(temp) / "python3", f': >"{started}"\nexec sleep {LIFE}')
            job = subprocess.Popen(["bash", str(ROOT / "scripts" / "test-job.sh")], stdout=subprocess.DEVNULL,
                                   env={**ENV, "PATH": f"{temp}{os.pathsep}{ENV['PATH']}", "TMPDIR": temp})
            while not started.exists():
                time.sleep(0.05)
            job.terminate()
            self.assertGreater(job.wait(timeout=LIFE / 4), 128)


if __name__ == "__main__":
    unittest.main()
