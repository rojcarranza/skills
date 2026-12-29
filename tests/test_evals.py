"""The record of the agent runs in evals/: what it takes for the free check to accept it.

Intent: a change to the words of a skill or command is proved with real runs, so a pull request whose record
is stale, shows a failed case or cannot be read is refused.
"""

import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

from project import ROOT, refusing_own_temporary_folder

spec = importlib.util.spec_from_file_location("evals_run", ROOT / "evals" / "run.py")
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)

# One whole run of each case, shaped as claude plugin eval 2.1.358 reports it, cut to what record() reads.
RESULT = {
    "claudeVersion": "2.1.358",
    "partial": False,
    "suite": {"modelOverride": run.MODEL},
    "cases": [{"name": name, "arms": {"with": [{"passed": True, "error": None}]}} for name in run.cases(ROOT)],
}


def record(root, result, ran_with=None, said="Stage 1 Idea", traces=None):
    """run.record(), with a trace for each run in which the shell answered with `said`."""
    with tempfile.TemporaryDirectory() as temp:
        if traces is None:
            traces = sum(len(case["arms"]["with"]) for case in result["cases"])
        block = {"type": "tool_result", "content": said, "is_error": True}
        files = [pathlib.Path(temp) / f"run-{number}.jsonl" for number in range(traces)]
        for file in files:
            file.write_text(json.dumps({"message": {"content": [block]}}) + "\n")
        return run.record(root, result, ran_with or run.words_hash(root), files)


class TheCommittedRecord(unittest.TestCase):
    def test_it_shows_every_case_passing_with_these_words(self):
        # run.refusals() looks at each case there is, so with none it finds nothing to refuse.
        self.assertNotEqual(run.cases(ROOT), [], "evals/ holds no case, so its record shows nothing")
        self.assertEqual(run.refusals(ROOT), [], "run python3 evals/run.py and commit evals/result.json")


class TheCheck(unittest.TestCase):
    """On a copy of this repository's words and cases, with a record of its own words.

    Bounded: every file the hash covers, and every count from 0 to RUNS + 1 for each case.
    """

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = pathlib.Path(temp.name)
        for folder in ("skills", "commands", "evals", "eval-path", ".claude-plugin"):
            shutil.copytree(ROOT / folder, self.root / folder, ignore=shutil.ignore_patterns("results", "__pycache__"))
        three = json.loads(json.dumps(RESULT))
        for case in three["cases"]:
            case["arms"]["with"] *= run.RUNS
        self.record = record(self.root, three)
        self.save(self.record)

    def save(self, record):
        (self.root / "evals" / "result.json").write_text(json.dumps(record))

    def test_it_accepts_a_record_of_these_words(self):
        self.assertEqual(run.refusals(self.root), [])

    def test_any_change_to_the_words_or_cases_is_refused(self):
        stale = ["the skill words, commands or cases changed since the runs"]
        covered = [p for p in self.root.rglob("*") if p.is_file() and p.name != "result.json"
                   and (p.suffix == ".md" or p.relative_to(self.root).parts[0] in ("evals", "eval-path", ".claude-plugin"))]
        for expected in ("skills/new-project/SKILL.md", "skills/verify-code/SKILL.md", "commands/firstmate.md",
                         "evals/run.py", "evals/early-code-refused/fixture.sh", "eval-path/mktemp",
                         ".claude-plugin/plugin.json"):
            self.assertIn(self.root / expected, covered)
        for file in covered:
            held = file.read_bytes()
            for change in (lambda: file.write_bytes(held + b"x"), file.unlink, lambda: file.rename(f"{file}.old.md")):
                change()
                self.assertEqual(run.refusals(self.root)[:1], stale, file.relative_to(self.root))
                pathlib.Path(f"{file}.old.md").unlink(missing_ok=True)
                file.write_bytes(held)
        for added in ("skills/new-project/references/7-more.md", "commands/more.md",
                      "evals/early-code-refused/graders/more.md"):
            (self.root / added).write_text("More.\n")
            self.assertEqual(run.refusals(self.root), stale, added)
            (self.root / added).unlink()

    def test_a_case_that_did_not_pass_every_run_is_refused(self):
        for name in run.cases(self.root):
            for passes in range(run.RUNS + 2):
                for runs in range(run.RUNS + 2):
                    record = json.loads(json.dumps(self.record))
                    record["cases"][name] = {"passes": passes, "runs": runs}
                    self.save(record)
                    self.assertEqual(not run.refusals(self.root), passes == runs == run.RUNS, (name, passes, runs))
            del record["cases"][name]
            self.save(record)
            self.assertEqual(run.refusals(self.root), [f"case {name} passed 0 of 0 runs, and needs 3 of 3"])

    def test_a_record_it_cannot_read_is_refused(self):
        file = self.root / "evals" / "result.json"
        unreadable = ["", "{", "[]", "null", json.dumps({**self.record, "cases": None})]
        unreadable += [json.dumps({k: v for k, v in self.record.items() if k != key}) for key in ("hash", "cases")]
        unreadable.append(json.dumps({**self.record, "cases": {name: {} for name in self.record["cases"]}}))
        for text in unreadable:
            file.write_text(text)
            self.assertIn("cannot be read", "".join(run.refusals(self.root)), text[:60])
        file.unlink()
        self.assertIn("cannot be read", "".join(run.refusals(self.root)))


class TheTraces(unittest.TestCase):
    """Intent: a set of runs leaves none of claude's temporary folders behind. claude leaves them read-only, so a
    plain removal fails, and it names them otherwise on a Mac."""

    # As claude 2.1.358 names them on Linux and on macOS.
    NAMES = ("claude-eval-2fRbCP", "e-MFshzb")

    def kept(self, name, keep):
        temp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(lambda: run.discard(temp))
        folder = temp / name
        for name in ("out", "config", "sealed"):
            (folder / name).mkdir(parents=True)
        (folder / "out" / "trace.jsonl").write_text("{}\n")
        # The modes claude 2.1.358 leaves behind.
        (folder / "sealed").chmod(0)
        folder.chmod(0o500)
        result = {"cases": [{"name": "a", "arms": {"with": [{"tracePath": str(folder / "out" / "trace.jsonl")}]}}]}
        traces = run.keep_traces(result, temp, keep)
        self.assertEqual([trace.read_text() for trace in traces], ["{}\n"])
        return folder.exists()

    def test_the_folder_claude_leaves_is_removed(self):
        for name in self.NAMES:
            with self.subTest(name):
                self.assertFalse(self.kept(name, False))

    def test_it_stays_when_the_person_asked_to_keep_it(self):
        for name in self.NAMES:
            with self.subTest(name):
                self.assertTrue(self.kept(name, True))


class TheRecord(unittest.TestCase):
    def test_a_run_that_failed_or_errored_counts_as_no_pass(self):
        result = json.loads(json.dumps(RESULT))
        first, second = result["cases"][0], result["cases"][1]
        first["arms"]["with"][0]["passed"] = False
        second["arms"]["with"][0]["error"] = "timed out"
        cases = record(ROOT, result)["cases"]
        self.assertEqual(cases[first["name"]], {"passes": 0, "runs": 1})
        self.assertEqual(cases[second["name"]], {"passes": 0, "runs": 1})

    def test_a_run_that_stopped_early_is_not_recorded(self):
        with self.assertRaisesRegex(SystemExit, "stopped early"):
            record(ROOT, {**RESULT, "partial": True})

    def test_words_changed_during_the_runs_are_not_recorded(self):
        with self.assertRaisesRegex(SystemExit, "changed during the runs"):
            record(ROOT, RESULT, ran_with="0" * 64)

    def test_runs_without_a_trace_or_a_shell_are_not_recorded(self):
        with self.assertRaisesRegex(SystemExit, "left no trace"):
            record(ROOT, RESULT, traces=len(RESULT["cases"]) - 1)
        with self.assertRaisesRegex(SystemExit, "shell did not work in run-0"):
            record(ROOT, RESULT, said="Sandbox is required but failed to initialize: Failed to create bridge sockets")

    def test_a_shell_the_sandbox_could_not_start_is_seen(self):
        """What Claude Code 2.1.358 answered a command with, its shell's path made generic."""

        def trace(content, is_error):
            block = {"type": "tool_result", "content": content, "is_error": is_error}
            return json.dumps({"message": {"content": [block]}}) + "\n"

        for said in (
            "Sandbox is required but failed to initialize: Failed to create bridge sockets after 5 attempts.",
            "Exit code 1\nbwrap: execvp /usr/local/bin/zsh: No such file or directory",
            "Exit code 1\nok\n/bin/bash: line 1: /tmp/claude-eval-a/tmp/claude-1000/cwd-3d54: Read-only file system",
        ):
            self.assertTrue(run.broken_shell(trace(said, True)), said)
            self.assertFalse(run.broken_shell(trace(said, False)), "a file that quotes the words is no broken shell")
        self.assertFalse(run.broken_shell(trace("Exit code 1\nRefused: a piece is not done.", True)))
        self.assertFalse(run.broken_shell(trace("touch: cannot touch '/etc/a': Read-only file system", True)))


class TheTemporaryFolder(unittest.TestCase):
    """claude forbids the shell to write anywhere in /tmp, also in the project folder a run keeps there."""

    def setUp(self):
        # A test that did not quote its path passed until somebody's TMPDIR held a space, so here it always does.
        temp = tempfile.TemporaryDirectory(prefix="a folder ")
        self.addCleanup(temp.cleanup)
        self.home = pathlib.Path(temp.name)

    def test_a_shared_temporary_folder_is_replaced_by_one_in_the_home_folder(self):
        for shared in ("/tmp", "/tmp/session", "/var/tmp", "/dev/shm"):
            folder = pathlib.Path(run.temp_folder(shared, self.home))
            self.assertEqual(folder.parent, self.home / ".cache", shared)
            self.assertTrue(folder.is_dir())

    def test_a_private_temporary_folder_stays(self):
        for private in ("/var/folders/ab/T", "/home/someone/tmp", "/tmpfiles"):
            self.assertIsNone(run.temp_folder(private, self.home), private)
        self.assertFalse((self.home / ".cache").exists())

    def test_a_plain_mktemp_makes_it_where_the_runs_may_write(self):
        """On a Mac the sandbox refused what a plain mktemp makes, and one agent's trial then ran in the owner's
        project. These are the ways to call it with no path."""
        env = {**run.environment(os.environ), "TMPDIR": str(self.home)}
        sandbox = refusing_own_temporary_folder(self.home)
        for words in ("", "-d", "-q -d", "-dq", "-t trial.XXXXXX", "-d -t trial.XXXXXX", "-dt trial.XXXXXX"):
            with self.subTest(words):
                done = subprocess.run([*sandbox, "sh", "-c", f"mktemp {words}"], env=env, capture_output=True, text=True)
                made = pathlib.Path(done.stdout.strip())
                self.assertEqual((done.returncode, made.parent), (0, self.home), done.stderr)
                self.assertEqual(made.is_dir(), "d" in words)

    def test_mktemp_keeps_to_a_path_it_is_given(self):
        env = {**run.environment(os.environ), "TMPDIR": str(self.home / "other")}
        (self.home / "other").mkdir()
        for words in (["-d", f"{self.home}/a.XXXXXX"], ["-d", "a.XXXXXX"], ["-d", "-p", self.home, "a.XXXXXX"],
                      ["-dp", self.home, "a.XXXXXX"]):
            with self.subTest(words):
                done = subprocess.run(["mktemp", *words], env=env, cwd=self.home, capture_output=True, text=True)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertEqual(self.home.joinpath(done.stdout.strip()).parent, self.home)


if __name__ == "__main__":
    unittest.main()
