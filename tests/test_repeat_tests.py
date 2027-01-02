"""The script of repeat-tests, run with real test runners' output and real programs.

Intent, from the owner's request for one shared script: it runs a test command N rounds, adds a second copy and load
by the owner's rule (under half busy: both; half busy or more: no load, and the second copy once), fails when no test
ran, counts only rounds that the second copy overlapped, and ends everything it started, also when it is stopped.
"""

import concurrent.futures
import contextlib
import importlib.util
import itertools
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
import unittest.mock
import uuid

from project import ROOT, programs, tlc

SCRIPT = ROOT / "skills" / "repeat-tests" / "scripts" / "repeat.py"
READINGS = ROOT / "tests" / "readings"
MODELS = ROOT / "proofs" / "tla"
TOOLS = pathlib.Path(os.environ.get("NEW_PROJECT_TOOLS") or pathlib.Path.home() / ".cache" / "new-project")

spec = importlib.util.spec_from_file_location("repeat", SCRIPT)
repeat = importlib.util.module_from_spec(spec)
# Python would leave its __pycache__ in the skill's folder, which people install whole.
sys.dont_write_bytecode = True
spec.loader.exec_module(repeat)

# As if no other work ran, and as if it kept every processor busy.
QUIET, BUSY = ("--busy-at", "101"), ("--busy-at", "0")

# Every program below ends itself after this many seconds, whatever the script or the test does. It is longer than any
# wait for the script to end them, so a program that ended by itself is never taken for one that was ended.
LIFE = 180
WAIT = 75
# The most programs that one forking program below starts, in all.
FORKS = 150

BILL = f"import signal; signal.alarm({LIFE})" + """
import os, pathlib, time, unittest
here, copy = pathlib.Path(__file__).parent, os.environ["REPEAT_COPY"]

class Bill(unittest.TestCase):
    def test_total(self):
        with open(here / "ran", "a") as file:
            file.write(copy)
        {body}

def times(which):
    return (here / "ran").read_text().count(which)

def meet(round):
    while times("12".replace(copy, "")) < round: time.sleep(0.01)
    # The part of the test that the other copy runs beside.
    time.sleep(0.5)
"""
# Each copy's test waits until the other's of that round has started, so they overlap on the slowest computer.
MEETS = "meet(times(copy))"
# One copy at a time gets in, as with SwiftPM's lock on its build folder.
LOCKED = f"import signal; signal.alarm({LIFE})" + """
import fcntl, os, pathlib, sys
here = pathlib.Path(__file__).parent
if not (here / "open").exists():
    lock = open(here / "lock", "w")
    fcntl.flock(lock, fcntl.LOCK_EX)
    os.set_inheritable(lock.fileno(), True)
{more}
os.execv(sys.executable, [sys.executable, "-m", "unittest", "-v"])
"""
# Programs that are hard to end: one that ignores TERM, one that also has a session of its own, one with an empty
# environment, and one that ignores TERM and starts another every few milliseconds, which it also does between a look and a signal.
FAMILY = f"FORKS = {FORKS}; import signal; signal.alarm({LIFE})" + """
import os, pathlib, subprocess, sys, time
here, kind = pathlib.Path(__file__).parent, sys.argv[1]
def more(kind, **how):
    return subprocess.Popen([sys.executable, __file__, kind], **how)
if kind == "all":
    more("deaf"); more("daemon", start_new_session=True); more("bare", env={}); more("forks")
    while len(list(here.glob("up-*"))) < 4: time.sleep(0.01)
    print("Test run started.", flush=True)
    (here / ("all-" + os.environ["REPEAT_COPY"])).touch()
if kind in ("deaf", "daemon", "forks"): signal.signal(signal.SIGTERM, signal.SIG_IGN)
if kind != "all" and kind != "leaf": (here / ("up-" + kind)).touch()
for _ in range(FORKS if kind == "forks" else 0):
    more("leaf"); time.sleep(0.03)
time.sleep(2 if kind == "leaf" else 300)
"""


def until(true, seconds=90):
    end = time.monotonic() + seconds
    while not (found := true()):
        if time.monotonic() > end:
            raise AssertionError(f"not so after {seconds} seconds")
        time.sleep(0.02)
    return found


def gone(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    return False


def under(front):
    now = programs()
    found, reach = {}, [front]
    while reach:
        parent = reach.pop()
        new = {pid: said for pid, (above, said) in now.items() if above == parent}
        found.update(new)
        reach += new
    return found


class Fixture:
    """A folder with the test files a run uses, and the runs in it."""

    def __init__(self, **files):
        self.runs = []
        self.path = pathlib.Path(tempfile.mkdtemp(prefix="repeat-fixture-")).resolve()
        for name, text in files.items():
            (self.path / f"{name}.py").write_text(text)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        # Again until none is left: a program can start another between the look and the signal.
        end = time.monotonic() + 20
        while rest := {**self.left(), **{pid: "" for run in self.runs if run.poll() is None for pid in (*under(run.pid), run.pid)}}:
            for pid in rest:
                with contextlib.suppress(OSError):
                    os.kill(pid, signal.SIGKILL)
            if time.monotonic() > end:
                raise AssertionError(f"still running: {rest}")
        shutil.rmtree(self.path, ignore_errors=True)

    def left(self):
        """What still runs from this folder, by the programs that name it in their command."""
        return {pid: said for pid, (_, said) in programs().items() if str(self.path) in said}

    def start(self, *args):
        (self.path / "tmp").mkdir(exist_ok=True)
        run = subprocess.Popen(
            [sys.executable, str(SCRIPT), *args], cwd=self.path, env={**os.environ, "TMPDIR": str(self.path / "tmp")},
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
        self.runs.append(run)
        return run

    def run(self, *args):
        run = self.start(*args)
        said = run.communicate(timeout=LIFE)[0]
        return run.returncode, said

    def ran(self):
        """The copies whose test ran, in order."""
        return (self.path / "ran").read_text() if (self.path / "ran").exists() else ""


UNITTEST = ("--", sys.executable, "-m", "unittest", "-v")


class WhatRunnersWrite(unittest.TestCase):
    """Rule: a run in which no test ran never passes, and a copy's tests start when its runner says so.

    Each reading is what the runner wrote for a small project with one or two tests and one that is skipped, and, as
    "-none", when its filter matched no test. Most runners end that with exit code 0.
    """

    # The tests that ran, and whether the output names a start.
    WROTE = {
        "unittest": (2, True), "unittest-none": (0, False),
        "pytest": (2, True), "pytest-quiet": (1, False), "pytest-none": (0, True),
        "cargo": (1, True), "cargo-none": (0, False),
        "go": (1, True), "go-cached": (0, True), "go-none": (0, False),
        "node": (1, False), "node-tap": (1, True), "node-none": (0, False),
        "jest": (1, False), "jest-none": (0, False),
        "vitest": (1, True), "vitest-none": (0, True),
        "bats": (1, True), "bats-none": (0, False),
        "swift": (2, True), "swift-none": (0, False),
    }

    def test_only_tests_that_ran_are_counted(self):
        self.assertEqual(sorted(self.WROTE), sorted(p.stem for p in READINGS.glob("*.txt")))
        for name, (ran, starts) in self.WROTE.items():
            with self.subTest(name):
                output = repeat.Output()
                for moment, line in enumerate((READINGS / f"{name}.txt").read_text().splitlines()):
                    output.line(line, moment)
                self.assertEqual((output.ran, output.began is not None), (ran, starts))
                if ran and starts:
                    self.assertLess(output.began, output.ended)


class WhichRoundsCount(unittest.TestCase):
    def test_every_round_there_can_be(self):
        """Rule: a round counts only when tests ran and passed in each copy, and there was a moment at which tests of
        both ran, or other work kept the computer half busy and a round had counted with a second copy.

        Bounded: every pair of copies with three exit codes, up to two tests, and starts and ends on four moments.
        """
        copies = [
            (code, ran, began, ended)
            for code, ran, began, ended in itertools.product((0, 1, -9), (0, 1, 2), (None, 0, 1, 2, 3), (0, 1, 2, 3))
            if began is None or began <= ended
        ]

        def passed(copy):
            return copy[0] == 0 and copy[1] > 0

        def at_work(copy, moment):
            return copy[2] is not None and copy[2] < moment < copy[3]

        tried = counted = 0
        for busy, overlapped in itertools.product((False, True), repeat=2):
            for one in copies:
                self.assertEqual(
                    repeat.judge([one], busy, overlapped)[0] == "counts", passed(one) and busy and overlapped, one)
                for two in copies:
                    met = any(at_work(one, moment) and at_work(two, moment) for moment in (0.5, 1.5, 2.5))
                    counts = repeat.judge([one, two], busy, overlapped)[0] == "counts"
                    if counts != (passed(one) and passed(two) and met):
                        self.fail(f"{one} beside {two}: counts is {counts}")
                    tried, counted = tried + 1, counted + counts
        self.assertEqual(tried, 4 * len(copies) ** 2)
        self.assertGreater(counted, 0)


class ARun(unittest.TestCase):
    def test_a_quiet_computer_gets_load_and_a_second_copy_in_every_round(self):
        body = MEETS + "\n        while not (here / 'go').exists(): time.sleep(0.01)"
        with Fixture(test_bill=BILL.format(body=body)) as fixture:
            run = fixture.start("--rounds", "3", *QUIET, *UNITTEST)
            until(lambda: len(fixture.ran()) == 2)
            load = [pid for pid, said in under(run.pid).items() if "range(1000000)" in said]
            (fixture.path / "go").touch()
            said = run.communicate(timeout=LIFE)[0]
            self.assertEqual(run.returncode, 0, said)
            rounds = len(re.findall("^round", said, re.M))
            self.assertEqual(sorted(fixture.ran()), sorted("12" * rounds), said)
            named = re.search(r"^round 1: .*load on (\d+) processor", said, re.M)
            self.assertTrue(named, said)
            self.assertEqual(len(load), int(named[1]))
            self.assertIn("ok: 3 rounds passed with 1 test in each copy, 3 beside a second copy, 3 under added load.", said)
            self.assertEqual(os.listdir(fixture.path / "tmp"), [], "it left its output")

    def test_a_busy_computer_gets_no_load_and_one_second_copy(self):
        """The processors are kept busy here, so this also reads them for real."""
        with Fixture(test_bill=BILL.format(body="meet(1)")) as fixture:
            work = [subprocess.Popen([sys.executable, "-c", f"import signal; signal.alarm({LIFE})\nwhile True: pass", str(fixture.path)]) for _ in range(os.cpu_count())]
            try:
                code, said = fixture.run("--rounds", "3", *UNITTEST)
            finally:
                for process in work:
                    process.kill()
                    process.wait()
            self.assertEqual(code, 0, said)
            # A round that did not count is tried again beside a second copy.
            self.assertEqual(fixture.ran().count("2"), said.count("not counted") + 1, said)
            self.assertEqual(fixture.ran().count("1"), said.count("not counted") + 3, said)
            self.assertIn("1 beside a second copy, 0 under added load.", said)

    def test_copies_that_ran_one_after_the_other_do_not_count(self):
        with Fixture(test_bill=BILL.format(body="time.sleep(0.2)"), locked=LOCKED.format(more="")) as fixture:
            code, said = fixture.run("--rounds", "1", *QUIET, "--", sys.executable, "locked.py")
            self.assertEqual(code, 2, said)
            self.assertIn("3 rounds in a row did not count, 0 of 1 did", said)
            self.assertEqual(sorted(fixture.ran()), list("111222"), said)

    def test_a_round_that_did_not_count_is_run_again(self):
        # The copies of the first round share a lock. Then the lock is open, and they meet.
        more = 'if (here / "ran").exists(): (here / "open").touch()'
        body = "times(copy) > 1 and meet(times(copy))"
        with Fixture(test_bill=BILL.format(body=body), locked=LOCKED.format(more=more)) as fixture:
            code, said = fixture.run("--rounds", "1", *QUIET, "--", sys.executable, "locked.py")
            self.assertEqual(code, 0, said)
            self.assertIn("round 1: not counted", said)
            self.assertIn("ok: 1 round passed", said)

    def test_a_run_without_tests_fails(self):
        only_one = 'import os, sys, unittest\nclass T(unittest.TestCase):\n    def test_a(self): pass\n' \
                   'if __name__ == "__main__": unittest.main(argv=["x", "-v"] + (["-k", "none"] if os.environ["REPEAT_COPY"] == "2" else []))\n'
        with Fixture(test_bill=BILL.format(body="pass"), one=only_one) as fixture:
            cases = (
                ("a command that says nothing", ["true"], "the command ended with exit code 0"),
                ("a filter that matches no test", [*UNITTEST[1:], "-k", "nothing"], "the command ended with exit code 5"),
                ("a command that breaks before its tests", ["sh", "-c", "echo no such scheme; exit 65"], "the command ended with exit code 65"),
                ("a second copy without tests", [sys.executable, "one.py"], "the second copy ended with exit code 5"),
            )
            with concurrent.futures.ThreadPoolExecutor(4) as pool:
                ends = list(pool.map(lambda case: fixture.run("--rounds", "1", *QUIET, "--", *case[1]), cases))
            for (name, _, who), (code, said) in zip(cases, ends):
                with self.subTest(name):
                    self.assertEqual(code, 2, said)
                    self.assertIn(f"no test ran that this script can see: {who}", said)
                    self.assertNotIn("ok:", said)

    def test_a_failure_in_either_copy_fails_the_run_and_is_shown(self):
        for copy, name in (("1", "the command"), ("2", "the second copy")):
            with self.subTest(name), Fixture(test_bill=BILL.format(body=f'self.assertNotEqual(copy, "{copy}", "off by one")')) as fixture:
                code, said = fixture.run("--rounds", "2", *QUIET, *UNITTEST)
                self.assertEqual(code, 1, said)
                self.assertIn(f"round 1: a test failed: {name} ended with exit code 1", said)
                self.assertIn("off by one", said)
                kept = re.search(r"^--- the end of (.*)$", said, re.M)[1]
                self.assertIn("off by one", pathlib.Path(kept).read_text())

    def test_a_runner_it_does_not_know_needs_the_options(self):
        with Fixture(test_bill=BILL.format(body=MEETS)) as fixture:
            quiet = [*UNITTEST[1:-1]]
            code, said = fixture.run("--rounds", "1", *QUIET, "--", *quiet)
            self.assertEqual(code, 2, said)
            self.assertIn("does not say when its first test starts", said)
            code, said = fixture.run("--rounds", "1", *QUIET, "--starts-at-once", "--", *quiet)
            self.assertEqual(code, 0, said)
            mine = ["sh", "-c", "echo begin; sleep 1; echo checked 7 things"]
            code, said = fixture.run("--rounds", "1", *QUIET, "--starts", "^begin", "--count", r"checked (\d+)", "--", *mine)
            self.assertEqual(code, 0, said)
            self.assertIn("passed, 7 tests", said)


    def test_a_load_that_ended_early_fails_the_run(self):
        body = MEETS + "\n        while not (here / 'go').exists(): time.sleep(0.01)"
        with Fixture(test_bill=BILL.format(body=body)) as fixture:
            run = fixture.start("--rounds", "1", *QUIET, *UNITTEST)
            until(lambda: len(fixture.ran()) == 2)
            os.kill([pid for pid, said in under(run.pid).items() if "range(1000000)" in said][0], signal.SIGKILL)
            (fixture.path / "go").touch()
            said = run.communicate(timeout=WAIT)[0]
            self.assertEqual(run.returncode, 2, said)
            self.assertIn("a program that kept a processor busy ended early", said)

    def test_a_command_it_cannot_start_fails(self):
        with Fixture() as fixture:
            code, said = fixture.run("--rounds", "1", *QUIET, "--", str(fixture.path / "gone"))
            self.assertEqual(code, 2, said)
            self.assertIn("cannot start the command", said)

    def test_options_it_cannot_use_are_refused(self):
        with Fixture() as fixture:
            for args, words in (
                (["--rounds", "0", "--", "true"], "--rounds has to be 1 or more"),
                (["--rounds", "3"], "no command given"),
                (["--count", "(a)(b)", "--", "true"], "--count takes one group at most"),
                (["--starts", "(", "--", "true"], "not a regular expression"),
            ):
                with self.subTest(args):
                    code, said = fixture.run(*args)
                    self.assertEqual(code, 2, said)
                    self.assertIn(words, said)


class NothingStaysBehind(unittest.TestCase):
    """Rules R14 and R15 of VISION.md. proofs/tla/RepeatStops.tla holds both for every order of its steps, and these
    play the orders that break a script without one of the steps."""

    def test_what_a_command_leaves_running_is_ended_after_its_round(self):
        leaves = 'import os, subprocess, sys\nsubprocess.Popen([sys.executable, os.path.abspath("family.py"), "all"], stdout=subprocess.DEVNULL, ' \
                 'start_new_session=True)\nos.execv(sys.executable, [sys.executable, "-m", "unittest", "-v"])\n'
        body = "while not (here / ('all-' + copy)).exists(): time.sleep(0.01)"
        family = FAMILY.replace("[sys.executable, __file__", '[sys.executable, str(here / "family.py")')
        with Fixture(test_bill=BILL.format(body=body), family=family, leaves=leaves) as fixture:
            code, said = fixture.run("--rounds", "1", *QUIET, "--starts-at-once", "--", sys.executable, "leaves.py")
            self.assertEqual(code, 0, said)
            self.assertRegex(said, r"ended \d+ programs it left running")
            self.assertEqual(fixture.left(), {})

    def test_a_program_it_cannot_end_or_see_is_refused(self):
        """A program of another user cannot be signalled, and a sandbox can hide every program."""
        # Of its own, or a copy of this test that runs beside it is seen as well.
        mark = f"REPEAT_TESTS_{uuid.uuid4().hex}"
        held = subprocess.Popen(
            [sys.executable, "-c", f"import signal, time; signal.alarm({LIFE}); time.sleep({LIFE})"], env={**os.environ, mark: "1"})
        try:
            started = repeat.Started(-1, mark.encode())
            until(lambda: held.pid in started.look(marks=True))
            with unittest.mock.patch.object(repeat.os, "kill", side_effect=PermissionError):
                with self.assertRaises(repeat.Refused) as refused:
                    started.end()
            self.assertEqual(refused.exception.args, (2, f"could not end these processes: {held.pid}"))
            with unittest.mock.patch.object(repeat, "processes", return_value={}):
                with self.assertRaises(repeat.Refused) as refused:
                    started.end()
            self.assertEqual(refused.exception.args[0], 2)
        finally:
            held.kill()
            held.wait()

    def test_programs_that_take_long_to_end_are_waited_for(self):
        """On a busy computer the killed programs ended one by one for longer than the script waited, and it left them."""
        mark = f"REPEAT_TESTS_{uuid.uuid4().hex}"
        code = f"import signal, time; signal.alarm({LIFE}); signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep({LIFE})"
        held = [subprocess.Popen([sys.executable, "-c", code], env={**os.environ, mark: "1"}) for _ in range(3)]
        kill, ends = os.kill, {}

        def slow(pid, number):
            """The kill reaches one program each 6 s, so the last is there for 18 s."""
            if number == signal.SIGKILL:
                now = time.monotonic()
                if now >= ends.setdefault(pid, now + 6 * (len(ends) + 1)):
                    kill(pid, number)

        try:
            started = repeat.Started(-1, mark.encode())
            until(lambda: started.look(marks=True) >= {one.pid for one in held})
            with unittest.mock.patch.object(repeat.os, "kill", side_effect=slow):
                started.end()
            self.assertEqual([one.wait(WAIT) for one in held], [-signal.SIGKILL] * 3)
        finally:
            for one in held:
                one.kill()
                one.wait()

    def stop(self, how, moment):
        """Stops a run at that moment, and says how it ended, what it said and what is left of it."""
        family = f"{sys.executable} {{}}/family.py all"
        with Fixture(family=FAMILY) as fixture:
            run = fixture.start("--rounds", "2", *QUIET, "--", *family.format(fixture.path).split())
            worker = until(lambda: [pid for pid, said in under(run.pid).items() if str(SCRIPT) in said])[0]
            if moment != "before the first command":
                until(lambda: {p.name for p in fixture.path.glob("all-*")} == {"all-1", "all-2"})
            started = {**under(run.pid), **fixture.left()}
            started.pop(run.pid, None)
            if moment == "while it ends its programs":
                os.kill(run.pid, signal.SIGTERM)
                # One that ends on TERM is gone, and those that ignore it are still there.
                # Listing every program takes too long on a busy computer: they would all have ended by then.
                obeys = [pid for pid, said in started.items() if said.endswith("family.py bare")]
                until(lambda: any(map(gone, obeys)))
            # Where it has ended already all the same, there is nothing to stop, and nothing may be left either.
            with contextlib.suppress(ProcessLookupError):
                os.kill(worker if how == "kill of the worker" else run.pid, getattr(signal, how, signal.SIGKILL))
            said = run.communicate(timeout=WAIT)[0]

            def rest():
                now = programs()
                return {**{p: s for p, s in started.items() if now.get(p, (0, ""))[1] == s}, **fixture.left()}

            if how == "SIGKILL":
                # Nobody waits for the worker then, so its end is the event.
                until(lambda: not rest(), WAIT)
            return run.returncode, said, rest(), started

    def test_no_stop_leaves_a_program(self):
        self.every_moment({"SIGTERM": 143, "SIGINT": 130, "SIGHUP": 129, "kill of the worker": 2})

    def test_a_killed_script_leaves_no_program(self):
        self.every_moment({"SIGKILL": -9})

    @unittest.skipUnless(sys.platform == "darwin", "only a Mac refuses ps in Claude Code's sandbox")
    def test_these_tests_see_every_program_where_ps_is_refused(self):
        """Intent: the proof check accepts R14 and R15 in that sandbox. These tests once ran only where ps works."""
        with tempfile.TemporaryDirectory() as folder:
            ps = pathlib.Path(folder, "ps")
            ps.write_text(f"#!/bin/sh\n: >'{folder}/asked'\nexit 126\n")
            ps.chmod(0o755)
            with unittest.mock.patch.dict(os.environ, PATH=f"{folder}:{os.environ['PATH']}"):
                code, said, left, started = self.stop("kill of the worker", "while tests run")
            self.assertTrue(pathlib.Path(folder, "asked").exists())
        kinds = {said.split("family.py ")[1] for said in started.values() if "family.py " in said}
        # A "leaf" lives for two seconds, so none has to be there at that moment.
        self.assertEqual(kinds - {"leaf"}, {"all", "deaf", "daemon", "bare", "forks"})
        self.assertTrue(any("range(1000000)" in said for said in started.values()), "the load was not seen")
        self.assertEqual((code, left), (2, {}), said)

    def every_moment(self, hows):
        """Bounded: each of these stops, with the exit code it gives, at each moment below, with two copies that each
        started the family above, under load."""
        # A shell starts a background job, such as a check of proofs.sh, with SIGINT ignored. The script then ignores it
        # too, as a program under nohup does, so the signals get their usual meaning back before it starts.
        for number in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
            if signal.getsignal(number) == signal.SIG_IGN:
                signal.signal(number, signal.SIG_DFL)
                self.addCleanup(signal.signal, number, signal.SIG_IGN)
        moments = ("before the first command", "while tests run", "while it ends its programs")
        cases = list(itertools.product(hows, moments))
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            for (how, moment), (code, said, left, started) in zip(cases, pool.map(lambda case: self.stop(*case), cases)):
                with self.subTest(how=how, moment=moment):
                    self.assertEqual(left, {}, said)
                    if moment == "while tests run":
                        self.assertGreater(len(started), 10, "the family did not start")
                    if moment != "while it ends its programs":
                        self.assertEqual(code, hows[how], said)
                    self.assertNotIn("ok:", said)


class TheSpec(unittest.TestCase):
    """What scripts/proofs.sh does not run: it takes one broken setup for each rule."""

    def tlc(self, config):
        return tlc(TOOLS, MODELS / "RepeatStops.tla", (MODELS / config).read_text())

    def test_looking_again_is_needed_and_a_late_program_is_reached(self):
        wanted = {
            "RepeatStops.LooksAgain.cfg": "Error: Invariant R14 is violated",
            "RepeatStops.reached.cfg": "Error: Invariant NothingIsLate is violated",
        }
        self.assertEqual(sorted(wanted), sorted(p.name for p in MODELS.glob("RepeatStops*.cfg")))
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            for (config, words), said in zip(wanted.items(), pool.map(self.tlc, wanted)):
                self.assertIn(words, said, config)


if __name__ == "__main__":
    unittest.main()
