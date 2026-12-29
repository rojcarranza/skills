#!/usr/bin/env python3
"""Run a test command again and again on a busy computer, beside a second copy of itself.

    repeat.py [--rounds N] [--starts REGEX | --starts-at-once] [--count REGEX] -- command [argument]...

Before each round it reads how busy other work keeps the processors. Under half: it keeps the idle ones busy and runs
a second copy beside the command. Half or more: it adds no load, and runs the second copy only until one round has
counted with it.

A round counts when tests ran and passed in each copy, and the tests of the two copies ran at the same time. Three
rounds in a row that do not count end the run. So the script has to see in the output when the first test starts and
how many ran. It knows unittest (with -v), pytest, cargo, go test -v, node --test, Jest, Vitest, XCTest, Swift Testing
and TAP, which Bats writes. For another one, or one that names no start, give the options.

The command gets REPEAT_COPY, 1 or 2, so that the copies can use different folders or ports.
Everything the command and this script started is ended after each round, and also when this script is stopped or
killed.

Exit 0: every round asked for counted. 1: a test failed. 2: it could not judge, such as when no test ran.
128 and the signal's number: it was stopped. Needs Python 3.9 or newer, on Linux or macOS.
"""

import argparse
import ctypes
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid

HALF = 50
MISSES = 3
STOPS = (signal.SIGHUP, signal.SIGINT, signal.SIGTERM)

# When the first test starts. Only lines a runner writes before its tests: one it writes at the end, such as
# Xcode's second "Testing started", would make copies that ran one after the other look side by side.
STARTS = re.compile(
    r"^test\w* \([\w.]+\)"  # unittest -v
    r"|^=+ test session starts ="  # pytest
    r"|^running [1-9]\d* tests?$"  # cargo
    r"|^=== RUN "  # go test -v
    r"|^TAP version |^1\.\.[1-9]"  # node --test into a file, Bats
    r"|^\s*RUN\s+v\d"  # Vitest
    r"|\bTest Case '.+' started"  # XCTest
    r"|\bTest run started\.$"  # Swift Testing
)
SUMMARY = re.compile(
    r"^(?:=+ )?\d+ \w+.* in [\d.]+s\b"  # pytest
    r"|^test result: "  # cargo
    r"|^\s*Tests:?\s+\d"  # Jest, Vitest
)
IN_SUMMARY = re.compile(r"\b(\d+) (?:passed|failed|xfailed|xpassed)\b")
UNITTEST = re.compile(r"^Ran (\d+) tests? in ")
UNITTEST_SKIPPED = re.compile(r"^(?:OK|FAILED) \(.*?\bskipped=(\d+)")
NODE = re.compile(r"^(?:ℹ|#) (?:pass|fail) (\d+)$")
TAP = re.compile(r"^(?:not )?ok \d+(?! .*# skip\b)", re.I)
# Node counts a file in which no test matched as one test that passed, named after the file.
NODE_FILE = re.compile(r"^(?:[✔✖]|(?:not )?ok \d+ -) \S+\.[cm]?[jt]sx?(?: \([\d.]+ms\))?$")
SWIFT = re.compile(r"\bTest Case '.+' (?:passed|failed) |\bTest (?!run with ).+ (?:passed|failed) after [\d.]+ seconds")
GO = re.compile(r"^\s*--- (?:PASS|FAIL): ")
GO_PACKAGE = re.compile(r"^(?:ok|FAIL)\s+\S+\s+(\(cached\)|[\d.]+s)")
NOISE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|[\u200b\r]")

# It ends by itself when its starter is gone.
LOAD = """
import os, sys
while os.getppid() == int(sys.argv[1]):
    for _ in range(1000000): pass
"""


class Refused(Exception):
    """The run cannot pass. Holds the exit code and what to say."""


class Stopped(Exception):
    pass


class Output:
    """What one copy's output says so far: how many tests ran, and when the first started and the last ended."""

    def __init__(self, starts=None, count=None):
        self.starts, self.count = starts or STARTS, count
        self.began = self.ended = None
        self.sure = self.tap = self.node = self.node_files = self.go = 0

    def line(self, text, now):
        text = NOISE.sub("", text)
        self.start(text, now)
        before = self.ran + self.go
        if self.count:
            for found in self.count.finditer(text):
                self.sure += int(found[1] or 0) if self.count.groups else 1
        else:
            self.known(text)
        if self.ran + self.go > before:
            self.ended = now

    def start(self, text, now):
        if self.began is None and self.starts.search(text):
            self.began = now

    def known(self, text):
        if SUMMARY.search(text):
            self.sure += sum(map(int, IN_SUMMARY.findall(text)))
        elif UNITTEST.search(text):
            self.sure += int(UNITTEST.search(text)[1])
        elif UNITTEST_SKIPPED.search(text):
            self.sure -= int(UNITTEST_SKIPPED.search(text)[1])
        elif NODE.search(text):
            self.node += int(NODE.search(text)[1])
        elif NODE_FILE.search(text):
            self.node_files += 1
        elif TAP.search(text):
            self.tap += 1
        elif SWIFT.search(text):
            self.sure += 1
        elif GO.search(text):
            self.go += 1
        elif GO_PACKAGE.search(text):
            # Go prints an earlier run's lines again for a package it did not run.
            if GO_PACKAGE.search(text)[1] != "(cached)":
                self.sure += self.go
            self.go = 0

    @property
    def ran(self):
        # Node writes its tests as TAP too, and then their number.
        return self.sure + (max(0, self.node - self.node_files) if self.node else self.tap)


def judge(copies, busy, overlapped):
    """One finished round, as (verdict, seconds the copies' tests ran at the same time).

    copies: (exit code, tests that ran, first test's start or None, last test's end) for the command and, where it
    ran, its second copy. busy: other work kept the processors at least half busy. overlapped: a round has already
    counted with a second copy beside it.
    """
    if any(code and ran for code, ran, _, _ in copies):
        return "failed", 0
    if any(code or ran < 1 for code, ran, _, _ in copies):
        return "empty", 0
    if len(copies) == 1:
        return ("counts" if busy and overlapped else "alone"), 0
    if any(began is None for _, _, began, _ in copies):
        return "no start", 0
    beside = min(ended for _, _, _, ended in copies) - max(began for _, _, began, _ in copies)
    return ("counts", beside) if beside > 0 else ("apart", 0)


# --- the computer: processes and processors

if sys.platform == "darwin":
    LIBC = ctypes.CDLL(None, use_errno=True)

    class Process(ctypes.Structure):
        """proc_bsdinfo in <sys/proc_info.h>."""

        _fields_ = [
            ("flags", ctypes.c_uint32), ("status", ctypes.c_uint32), ("xstatus", ctypes.c_uint32),
            ("pid", ctypes.c_uint32), ("ppid", ctypes.c_uint32), ("ids", ctypes.c_uint32 * 7),
            ("names", ctypes.c_char * 48), ("more", ctypes.c_uint32 * 5), ("nice", ctypes.c_int32),
            ("start", ctypes.c_uint64), ("start_us", ctypes.c_uint64),
        ]

    def processes():
        """Every running process that can be read: {pid: (parent, session, start)}."""
        pids = (ctypes.c_int * 100000)()
        found = {}
        for pid in pids[:max(0, LIBC.proc_listallpids(pids, ctypes.sizeof(pids)))]:
            info = Process()
            # 3 is PROC_PIDTBSDINFO. An ended process gives nothing.
            if LIBC.proc_pidinfo(pid, 3, ctypes.c_uint64(0), ctypes.byref(info), ctypes.sizeof(info)) > 0:
                try:
                    found[pid] = info.ppid, os.getsid(pid), (info.start, info.start_us)
                except OSError:
                    pass
        return found

    def has_mark(pid, mark):
        # CTL_KERN, KERN_PROCARGS2. macOS leaves the environment out for its own programs, such as /bin/sleep.
        name, size = (ctypes.c_int * 3)(1, 49, pid), ctypes.c_size_t(1 << 20)
        text = ctypes.create_string_buffer(size.value)
        read = LIBC.sysctl(name, 3, text, ctypes.byref(size), None, ctypes.c_size_t(0)) == 0
        return read and b"\0" + mark in text.raw[:size.value]

    def ticks():
        """Processor time since the computer started, as (idle, all)."""
        read, size = (ctypes.c_uint32 * 4)(), ctypes.c_uint32(4)
        # 3 is HOST_CPU_LOAD_INFO: user, system, idle, nice.
        if LIBC.host_statistics(LIBC.mach_host_self(), 3, read, ctypes.byref(size)):
            raise OSError("the processors' load cannot be read")
        return read[2], sum(read)
else:
    def processes():
        """Every running process that can be read: {pid: (parent, session, start)}."""
        found = {}
        for pid in filter(str.isdigit, os.listdir("/proc")):
            try:
                with open(f"/proc/{pid}/stat", "rb") as file:
                    # The name before the last ")" can hold spaces.
                    state, parent, _, session, *rest = file.read().rpartition(b")")[2].split()
            except OSError:
                continue
            if state not in (b"Z", b"X"):
                found[int(pid)] = int(parent), int(session), int(rest[15])
        return found

    def has_mark(pid, mark):
        try:
            with open(f"/proc/{pid}/environ", "rb") as file:
                return b"\0" + mark in b"\0" + file.read()
        except OSError:
            return False

    def ticks():
        """Processor time since the computer started, as (idle, all)."""
        with open("/proc/stat") as file:
            spent = [int(n) for n in file.readline().split()[1:9]]
        return spent[3] + spent[4], sum(spent)


class Started:
    """Finds and ends what this run started.

    A program is this run's when it is in the worker's session, holds the run's mark in its environment, was seen
    under such a program, or is under one now. One of these alone misses some: a daemon leaves the session, and a
    program can be started with an empty environment.
    """

    def __init__(self, session, mark):
        self.session, self.mark, self.seen = session, mark, {}

    def look(self, marks=False):
        """The run's processes. Reading every mark is slow, so only an ending asks for it."""
        now = processes()
        if os.getpid() not in now:
            raise Refused(2, "cannot list this computer's processes, so nothing could be ended for sure")
        ours = {
            pid for pid, (_, session, start) in now.items()
            if session == self.session or self.seen.get(pid) == start or (marks and has_mark(pid, self.mark))
        }
        under = {}
        for pid, (parent, _, _) in now.items():
            under.setdefault(parent, []).append(pid)
        reach = list(ours)
        while reach:
            new = [pid for pid in under.get(reach.pop(), ()) if pid not in ours]
            ours.update(new)
            reach += new
        ours -= {os.getpid(), self.session}
        # A number is used again once its process has ended, so the start goes with it.
        self.seen = {pid: now[pid][2] for pid in ours}
        return ours

    def end(self, grace=0.0):
        """Ends them all, and says how many were still there after the grace. Looks again after each signal, for
        what a program started before the signal reached it."""
        left = None
        for number, wait in ((0, grace), (signal.SIGTERM, 2), (signal.SIGKILL, 10)):
            until = time.monotonic() + wait
            told, last = set(), None
            while True:
                ours = self.look(marks=True)
                # A killed program can take seconds to be gone on a busy computer. Only one that never goes is given up.
                if number == signal.SIGKILL and ours != last:
                    until, last = time.monotonic() + wait, ours
                if not ours:
                    return left or 0
                if number:
                    left = left or len(ours)
                    # A program may need its TERM only once to clean up, and ends on the second.
                    for pid in ours if number == signal.SIGKILL else ours - told:
                        try:
                            os.kill(pid, number)
                        except OSError:
                            pass
                    told |= ours
                if time.monotonic() >= until:
                    break
                time.sleep(0.05)
        raise Refused(2, f"could not end these processes: {', '.join(map(str, sorted(ours)))}")


# --- the run

class Run:
    def __init__(self, options, front, mark):
        self.options, self.front, self.mark = options, front, mark
        self.started = Started(os.getpid(), mark.encode())
        self.folder = None
        self.stopped = False

    def stop(self, *_):
        # Raising here could break off an ending. The next wait of the run raises instead.
        self.stopped = True

    def tick(self):
        """Every wait of a round goes through here, so that a stop or a killed front ends the run."""
        if self.stopped or os.getppid() != self.front:
            raise Stopped
        time.sleep(0.02)

    def other_work(self):
        """How busy the processors are, in percent, while nothing of this run is running."""
        idle, spent = ticks()
        until = time.monotonic() + 2
        while time.monotonic() < until:
            self.tick()
        now_idle, now_spent = ticks()
        return 100 - 100 * (now_idle - idle) // max(1, now_spent - spent)

    def start(self, command, output, **env):
        return subprocess.Popen(
            command, stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
            env={**os.environ, **env, self.mark: "1"},
            # A command that signals its own group must not reach this script or the other copy.
            preexec_fn=os.setpgrp,
        )

    def round(self, number, beside, load):
        """One round, as (exit code, output, its file) for each copy."""
        spinners = [
            self.start([sys.executable, "-I", "-S", "-c", LOAD, str(os.getpid())], subprocess.DEVNULL)
            for _ in range(load)
        ]
        copies = []
        for copy in (1, 2) if beside else (1,):
            path = os.path.join(self.folder, f"round-{number}-copy-{copy}.txt")
            output = Output(self.options.starts, self.options.count)
            if self.options.starts_at_once:
                output.began = time.monotonic()
            with open(path, "wb") as file:
                try:
                    # Python holds back what it writes to a file, and with it the line that names the start.
                    process = self.start(self.options.command, file, REPEAT_COPY=str(copy), PYTHONUNBUFFERED="1")
                except OSError as error:
                    raise Refused(2, f"cannot start the command: {error}")
            copies.append((process, output, open(path, "rb"), path, [b""]))
        look = 0
        running = True
        while running:
            # Before the read, so that nothing written before the end is missed.
            running = any([process.poll() is None for process, *_ in copies])
            now = time.monotonic()
            for process, output, file, _, rest in copies:
                *lines, rest[0] = (rest[0] + file.read()).split(b"\n")
                if process.returncode is not None and rest[0]:
                    lines.append(rest[0])
                    rest[0] = b""
                for line in lines:
                    output.line(line.decode(errors="replace"), now)
                # unittest names a test when it starts, and ends that line when the test does.
                output.start(rest[0].decode(errors="replace"), now)
            if now >= look:
                self.started.look()
                look = time.monotonic() + 0.5
            if running:
                self.tick()
        for _, _, file, _, _ in copies:
            file.close()
        if any(spinner.poll() is not None for spinner in spinners):
            raise Refused(2, "a program that kept a processor busy ended early")
        for spinner in spinners:
            spinner.kill()
            spinner.wait()
        return [(process.returncode, output, path) for process, output, _, path, _ in copies]

    def refuse(self, code, number, copies, why):
        """Says why, for the copy it is about, with the end of its output."""
        for name, (exit_code, output, path) in zip(("the command", "the second copy"), copies):
            if {"failed": exit_code and output.ran, "empty": exit_code or output.ran < 1, "no start": not output.began}[why]:
                break
        ended = f"signal {-exit_code}" if exit_code < 0 else f"exit code {exit_code}"
        said = {
            "failed": f"a test failed: {name} ended with {ended}",
            "empty": f"no test ran that this script can see: {name} ended with {ended}. "
                     "If tests did run, give --count (see --help)",
            "no start": f"the output of {name} does not say when its first test starts. Have the runner name each test, "
                        "or give --starts or --starts-at-once (see --help)",
        }[why]
        with open(path, "rb") as file:
            tail = b"\n".join(file.read().splitlines()[-30:]).decode(errors="replace")
        raise Refused(code, f"round {number}: {said}\n--- the end of {path}\n{tail}")

    def rounds(self):
        try:
            self.folder = tempfile.mkdtemp(prefix="repeat-tests-")
        except OSError as error:
            raise Refused(2, f"cannot make a temporary folder: {error}")
        self.started.look()
        counted = beside_rounds = loaded = missed = number = 0
        numbers = set()
        while counted < self.options.rounds:
            number += 1
            other = self.other_work()
            busy = other >= self.options.busy_at
            beside = not (busy and beside_rounds)
            load = 0 if busy else max(1, round((os.cpu_count() or 1) * (100 - other) / 100))
            copies = self.round(number, beside, load)
            left = self.started.end(grace=1)
            verdict, seconds = judge(
                [(code, output.ran, output.began, output.ended) for code, output, _ in copies], busy, beside_rounds > 0)
            if verdict in ("failed", "empty", "no start"):
                self.refuse(1 if verdict == "failed" else 2, number, copies, verdict)
            ran = [output.ran for _, output, _ in copies]
            how = f"other work {other}%, " + (f"load on {many(load, 'processor')}" if load else "no load added")
            if left:
                how += f", ended {many(left, 'program')} it left running"
            if verdict != "counts":
                missed += 1
                print(f"round {number}: not counted, the tests of the two copies did not run at the same time ({how})")
                if missed == MISSES:
                    raise Refused(2, f"{MISSES} rounds in a row did not count, {counted} of {self.options.rounds} did. The "
                                     "copies may wait for one lock or place in line, or hold their output back until "
                                     f"they end (see --help). Their output is in {self.folder}")
                continue
            missed = 0
            counted += 1
            numbers.update(ran)
            beside_rounds += beside
            loaded += bool(load)
            side = f"second copy beside it for {seconds:.2f} s" if beside else "no second copy"
            print(f"round {number}: passed, {many(ran[0], 'test')}, {side} ({how})")
        tests = f"{min(numbers)}" if len(numbers) == 1 else f"{min(numbers)} to {max(numbers)}"
        print(f"ok: {many(counted, 'round')} passed with {many(tests, 'test')} in each copy, {beside_rounds} beside a second copy, "
              f"{loaded} under added load.")
        shutil.rmtree(self.folder, ignore_errors=True)

    def work(self):
        """The whole run in the worker, as its exit code."""
        code = 0
        try:
            self.rounds()
        except Stopped:
            code = 2
            say("stopped" + (f". Its output so far is in {self.folder}" if self.folder else ""))
        except Refused as refused:
            code = refused.args[0]
            say(refused.args[1])
        finally:
            self.started.end()
        return code


def many(number, word):
    return f"{number} {word}" + ("" if number in (1, "1") else "s")


def say(text):
    try:
        sys.stdout.flush()
        print(f"repeat: {text}", file=sys.stderr, flush=True)
    except OSError:
        pass


def pattern(text):
    try:
        return re.compile(text)
    except re.error as error:
        raise argparse.ArgumentTypeError(f"not a regular expression: {error}")


def arguments():
    parser = argparse.ArgumentParser(
        usage=__doc__.split("\n\n")[1].strip(), description=__doc__.split("\n\n", 2)[2],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rounds", type=int, default=10, help="rounds that have to count, 10 by default")
    start = parser.add_mutually_exclusive_group()
    start.add_argument("--starts", type=pattern, metavar="REGEX", help="a line the runner writes when its tests start")
    start.add_argument("--starts-at-once", action="store_true",
                       help="the command never waits, for a lock, a build or a place in line, before its tests")
    parser.add_argument("--count", type=pattern, metavar="REGEX",
                        help="a line that shows tests ran: its first group is their number, or without a group each match is one test")
    parser.add_argument("--busy-at", type=int, default=HALF, metavar="PERCENT",
                        help="add no load from this much other work on, 50 by default")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    options = parser.parse_args()
    if options.command[:1] == ["--"]:
        del options.command[0]
    if not options.command:
        parser.error("no command given")
    if options.rounds < 1:
        parser.error("--rounds has to be 1 or more")
    if options.count and options.count.groups > 1:
        parser.error("--count takes one group at most")
    return options


def main():
    if not hasattr(os, "fork"):
        sys.exit("repeat: needs Linux or macOS. On Windows, run it in WSL.")
    options = arguments()
    mark = f"REPEAT_TESTS_{uuid.uuid4().hex}"
    front = os.getpid()
    # The worker holds the write end, so it closes however the worker ends.
    ended, holds = os.pipe()
    # One that was ignored from the start stays so, as under nohup.
    stops = [number for number in STOPS if signal.getsignal(number) != signal.SIG_IGN]
    signal.pthread_sigmask(signal.SIG_BLOCK, stops)
    # The worker does everything in a session of its own, and the front only waits. Each ends the programs when the
    # other is killed.
    worker = os.fork()
    if not worker:
        code = 2
        try:
            os.close(ended)
            os.setsid()

            run = Run(options, front, mark)
            for number in stops:
                signal.signal(number, run.stop)
            signal.pthread_sigmask(signal.SIG_UNBLOCK, stops)
            sys.stdout.reconfigure(line_buffering=True)
            code = run.work()
        except Refused as refused:
            say(refused.args[1])
        # The fork must never return into main.
        except BaseException as error:
            say(f"broke off: {error!r}")
        finally:
            os._exit(code)
    os.close(holds)
    stopped = []

    def pass_on(number, _):
        stopped.append(number)
        # Not reaped yet, so the number is still the worker's.
        os.kill(worker, signal.SIGTERM)

    for number in stops:
        signal.signal(number, pass_on)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, stops)
    os.read(ended, 1)
    for number in STOPS:
        signal.signal(number, signal.SIG_IGN)
    code = 2
    try:
        Started(worker, mark.encode()).end()
        _, status = os.waitpid(worker, 0)
        if os.WIFEXITED(status):
            code = os.WEXITSTATUS(status)
        else:
            say(f"the run was ended by signal {os.WTERMSIG(status)}")
    except Refused as refused:
        say(refused.args[1])
    sys.exit(128 + stopped[0] if stopped else code)


if __name__ == "__main__":
    main()
