#!/usr/bin/env python3
"""Run the agent cases in this folder with real Claude Code sessions and record the result.

    python3 evals/run.py                    three runs of each case whose words changed or that has not passed,
                                            recorded in evals/result.json after each case
    python3 evals/run.py --case NAME        one case (a glob), writes no record
    python3 evals/run.py --keep-temp        other options go to claude plugin eval, and write no record
    python3 evals/run.py --check            say whether the record still holds, without a session

Each run is a Claude session on your own sign-in: 57 for the whole suite. A change to the words of one skill or command
asks for its own cases, and for those that check that the skills stay quiet. A change to a name or description, to this
file, to eval-path/ or to plugin.json asks for every case.
"""

import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODEL = "claude-sonnet-5-6"
RUNS = 3
# What the sandbox answers when no command can run, or when none can write: the last is the shell failing to
# note its own folder in the temporary folder.
BROKEN_SHELL = re.compile(
    r"Sandbox is required but failed to initialize|bwrap: execvp|/cwd-[0-9a-f]+: Read-only file system")
FRONT_MATTER = re.compile(rb"---\r?\n.*?\n---\r?(\n|$)", re.DOTALL)
# What reading a record raises when the file is missing, is no JSON or lacks a part.
UNREADABLE = (OSError, ValueError, KeyError, TypeError, AttributeError)
# How claude names the temporary folder of a run, on Linux and on macOS.
RUN_FOLDER = re.compile(r"(claude-eval|e)-[A-Za-z0-9]{6}")
# claude forbids a run's shell to write anywhere in these, and the deny outranks the run's own folders.
SHARED_TEMP = ("/tmp", "/var/tmp", "/dev/shm")


def cases(root):
    return sorted(p.name for p in (root / "evals").iterdir() if p.is_dir() and p.name not in ("results", "__pycache__"))


def owner(path):
    """The skill or command whose words a file holds, from its path in the repository, or None when it is not of one."""
    if path.parts[0] == "skills" and len(path.parts) > 2:
        return path.parts[1]
    return path.stem if path.parts[0] == "commands" else None


def tested(root, case, names):
    """The one skill or command a case expects to start, or None when it checks them all."""
    grader = root / "evals" / case / "graders" / "skill-fired.md"
    words = grader.read_text() if grader.is_file() else ""
    named = [name for name in names if re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", words)]
    return named[0] if len(named) == 1 else None


def every_session_reads(path, data):
    """What an agent sees of a file before it starts the skill or command: its front matter, with the description."""
    if path.parts[0] == "skills" and path.parts[2:] != ("SKILL.md",):
        return None
    front = FRONT_MATTER.match(data)
    return front.group() if front else data


def words_hashes(root):
    """For each case, one hash of everything whose change asks for new runs of it."""
    def read(files):
        return {p.relative_to(root): p.read_bytes() for p in files if p.is_file() and not p.name.startswith(".")}

    words = read([*(root / "skills").rglob("*.md"), *(root / "commands").rglob("*.md")])
    always = read([root / ".claude-plugin" / "plugin.json", root / "evals" / "run.py", *(root / "eval-path").rglob("*")])
    names = {owner(path) for path in words} - {None}
    hashes = {}
    for case in cases(root):
        only = tested(root, case, names)
        held = {**always, **read((root / "evals" / case).rglob("*"))}
        for path, data in words.items():
            held[path] = data if only is None or owner(path) in (None, only) else every_session_reads(path, data)
        digest = hashlib.sha256()
        for name, data in sorted((path.as_posix(), data) for path, data in held.items() if data is not None):
            digest.update(f"{name}\0{len(data)}\0".encode() + data)
        hashes[case] = digest.hexdigest()
    return hashes


def recorded(root):
    """What evals/result.json says of each case. Raises one of UNREADABLE when a part of it cannot be read."""
    ran = json.loads((root / "evals" / "result.json").read_text())["cases"]
    for case in ran.values():
        case["hash"], case["passes"], case["runs"]
    return ran


def unproved(root, ran):
    """Each case that `ran` does not show passing with the words as they are now, with the reason."""
    found = {}
    for name, words in words_hashes(root).items():
        case = ran.get(name, {"hash": words, "passes": 0, "runs": 0})
        if case["hash"] != words:
            found[name] = f"case {name} has not run since its words changed"
        elif case["runs"] != RUNS or case["passes"] != RUNS:
            found[name] = f"case {name} passed {case['passes']} of {case['runs']} runs, and needs {RUNS} of {RUNS}"
    return found


def refusals(root):
    """Why evals/result.json does not show these words passing. Empty when it does."""
    if not cases(root):
        return ["evals/ holds no case, so its record shows nothing"]
    try:
        return list(unproved(root, recorded(root)).values())
    except UNREADABLE as error:
        return [f"evals/result.json cannot be read: {error!r}"]


def waiting(root):
    """The cases to run: every one when the record cannot be read."""
    try:
        return list(unproved(root, recorded(root)))
    except UNREADABLE:
        return cases(root)


def broken_shell(trace):
    """True when the sandbox gave the run no working shell, so the run says nothing about the skill."""
    for line in trace.splitlines():
        message = json.loads(line).get("message")
        content = message.get("content") if isinstance(message, dict) else None
        for block in content if isinstance(content, list) else []:
            if block.get("type") == "tool_result" and block.get("is_error"):
                if BROKEN_SHELL.search(json.dumps(block.get("content"))):
                    return True
    return False


def environment(given):
    """The runs' environment, from the one this script was given."""
    # A program that runs Claude Code may set these. A shell prefix or shell fails every command in the sandbox,
    # and so does a long temporary folder, whose sockets cannot be made.
    dropped = ("CLAUDE_CODE_SHELL_PREFIX", "CLAUDE_CODE_SHELL", "CLAUDE_CODE_TMPDIR")
    env = {k: v for k, v in given.items() if k not in dropped}
    # A login shell outside /bin or /usr may be hidden from the sandbox.
    env["SHELL"] = "/bin/bash"
    if sys.platform == "darwin":
        # Not in evals/, which the sandbox hides from the runs.
        env["PATH"] = f"{ROOT / 'eval-path'}{os.pathsep}{env['PATH']}"
    return env


def temp_folder(temp, home):
    """A new temporary folder for the runs when the shell could not write in `temp`, else None.

    claude keeps each run's project folder in the temporary folder. The new one stays short, for the sandbox's
    sockets.
    """
    held = pathlib.Path(temp).resolve()
    if not any(held.is_relative_to(pathlib.Path(shared).resolve()) for shared in SHARED_TEMP):
        return None
    (home / ".cache").mkdir(exist_ok=True)
    return tempfile.mkdtemp(prefix="ce-", dir=home / ".cache")


def discard(folder):
    """Remove a folder claude kept. It leaves folders there read-only, or with no permission at all."""
    try:
        folder.chmod(0o700)
        # From the top, so a folder is opened before the walk goes into it.
        for parent, names, _ in os.walk(folder):
            for name in names:
                path = os.path.join(parent, name)
                if not os.path.islink(path):
                    os.chmod(path, 0o700)
        shutil.rmtree(folder)
    except OSError as error:
        print(f"Could not remove {folder}: {error}", file=sys.stderr)


def keep_traces(result, out, keep):
    """Copy each run's trace beside the result, then remove claude's temporary folder unless asked to keep it."""
    kept = []
    for case in result["cases"]:
        for number, run in enumerate(case["arms"]["with"], 1):
            trace = pathlib.Path(run["tracePath"])
            if trace.is_file():
                kept.append(out / f"{case['name']}-{number}.jsonl")
                shutil.copy(trace, kept[-1])
                if not keep and RUN_FOLDER.fullmatch(trace.parents[1].name):
                    discard(trace.parents[1])
    return kept


def record(root, result, ran_with, traces):
    """The record with one result of claude plugin eval in it, of the words hashed before the runs started.

    A case that did not run keeps what the record said of it, with the hash of the words it ran with.
    """
    if result["partial"]:
        sys.exit("The run stopped early, so nothing is recorded.")
    if words_hashes(root) != ran_with:
        sys.exit("The words changed during the runs, so nothing is recorded.")
    if len(traces) != sum(len(case["arms"]["with"]) for case in result["cases"]):
        sys.exit("A run left no trace, so nothing is recorded.")
    broken = [trace.stem for trace in traces if broken_shell(trace.read_text())]
    if broken:
        sys.exit(f"The sandbox's shell did not work in {', '.join(broken)}, so nothing is recorded.")
    try:
        ran = recorded(root)
    except UNREADABLE:
        ran = {}
    for case in result["cases"]:
        arm = case["arms"]["with"]
        ran[case["name"]] = {
            "hash": ran_with[case["name"]],
            "passes": sum(run["passed"] and not run["error"] for run in arm),
            "runs": len(arm),
            "model": result["suite"]["modelOverride"],
            "claudeVersion": result["claudeVersion"],
        }
    return {"cases": {name: ran[name] for name in cases(root) if name in ran}}


def run_cases(case, options, more, out, env):
    """One run of claude plugin eval, of the cases that match or of all. Its exit code, result and traces."""
    command = [
        "claude", "plugin", "eval", str(ROOT),
        "--model", MODEL, "--runs", str(options.runs or RUNS),
        # Without this a second set of runs, without the skills, doubles the sessions.
        "--ablation", "none",
        "--no-publish", "--trust-plugin", "--scaffold", "--concurrency", "3",
        "--allow-tools", "Bash", "Write", "Edit",
        # For the traces, which show whether the shell worked.
        "--keep-temp",
        "--output-dir", str(out),
    ]
    if case:
        command += ["--case", case]
    code = subprocess.run(command + more, env=env).returncode
    try:
        result = json.loads((out / "aggregate-result.json").read_text())
    except (OSError, ValueError) as error:
        sys.exit(f"claude plugin eval left no result (exit {code}): {error}")
    return code, result, keep_traces(result, out, "--keep-temp" in more)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--case", help="run only the cases that match, and write no record")
    parser.add_argument("--runs", type=int, help="runs for each case, and write no record")
    parser.add_argument("--check", action="store_true")
    options, more = parser.parse_known_args()
    if options.check:
        found = refusals(ROOT)
        print("\n".join(found) or "ok: every case passed with these words.")
        sys.exit(bool(found))

    whole = not (options.case or options.runs or more)
    picks = [options.case]
    if whole:
        names = waiting(ROOT)
        if not names:
            found = refusals(ROOT)
            print("\n".join(found) or "ok: no case has to run, since every one passed with these words.")
            sys.exit(bool(found))
        print(f"{len(names) * RUNS} runs, {RUNS} of each: {', '.join(names)}", flush=True)
        # --case takes one pattern, so some of the cases run one after another, and all of them in one go.
        picks = [None] if names == cases(ROOT) else names

    out = ROOT / "evals" / "results" / "latest"
    shutil.rmtree(out, ignore_errors=True)
    env = environment(os.environ)
    temp = temp_folder(tempfile.gettempdir(), pathlib.Path.home())
    if temp:
        env["TMPDIR"] = temp
    before = words_hashes(ROOT)
    codes = []
    try:
        for pick in picks:
            code, result, traces = run_cases(pick, options, more, out / pick if whole and pick else out, env)
            codes.append(code)
            if whole:
                new = record(ROOT, result, before, traces)
                (ROOT / "evals" / "result.json").write_text(json.dumps(new, indent=2) + "\n")
    finally:
        if temp and "--keep-temp" not in more:
            discard(pathlib.Path(temp))
    sys.exit(max(codes))


if __name__ == "__main__":
    main()
