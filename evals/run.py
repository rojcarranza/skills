#!/usr/bin/env python3
"""Run the agent cases in this folder with real Claude Code sessions and record the result.

    python3 evals/run.py                    every case three times, then write evals/result.json
    python3 evals/run.py --case NAME        one case (a glob), writes no record
    python3 evals/run.py --keep-temp        other options go to claude plugin eval, and write no record
    python3 evals/run.py --check            say whether the record still holds, without a session

Each run is a Claude session on your own sign-in: 33 for the whole suite.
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
# How claude names the temporary folder of a run, on Linux and on macOS.
RUN_FOLDER = re.compile(r"(claude-eval|e)-[A-Za-z0-9]{6}")
# claude forbids a run's shell to write anywhere in these, and the deny outranks the run's own folders.
SHARED_TEMP = ("/tmp", "/var/tmp", "/dev/shm")


def cases(root):
    return sorted(p.name for p in (root / "evals").iterdir() if p.is_dir() and p.name not in ("results", "__pycache__"))


def words_hash(root):
    """One hash of everything whose change asks for new runs."""
    files = [*(root / "skills").rglob("*.md"), *(root / "commands").rglob("*.md")]
    files += [root / ".claude-plugin" / "plugin.json", root / "evals" / "run.py"]
    files += [p for case in cases(root) for p in (root / "evals" / case).rglob("*")]
    files += (root / "eval-path").rglob("*")
    digest = hashlib.sha256()
    for name, file in sorted((p.relative_to(root).as_posix(), p) for p in files):
        if file.is_file() and not file.name.startswith("."):
            data = file.read_bytes()
            digest.update(f"{name}\0{len(data)}\0".encode() + data)
    return digest.hexdigest()


def refusals(root):
    """Why evals/result.json does not show these words passing. Empty when it does."""
    try:
        record = json.loads((root / "evals" / "result.json").read_text())
        held, ran = record["hash"], {name: (case["passes"], case["runs"]) for name, case in record["cases"].items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        return [f"evals/result.json cannot be read: {error!r}"]
    found = []
    if held != words_hash(root):
        found.append("the skill words, commands or cases changed since the runs")
    for name in cases(root):
        passes, runs = ran.get(name, (0, 0))
        if runs != RUNS or passes != runs:
            found.append(f"case {name} passed {passes} of {runs} runs, and needs {RUNS} of {RUNS}")
    return found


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
    """The record for one whole result of claude plugin eval, of the words hashed before it started."""
    if result["partial"]:
        sys.exit("The run stopped early, so nothing is recorded.")
    if words_hash(root) != ran_with:
        sys.exit("The words changed during the runs, so nothing is recorded.")
    if len(traces) != sum(len(case["arms"]["with"]) for case in result["cases"]):
        sys.exit("A run left no trace, so nothing is recorded.")
    broken = [trace.stem for trace in traces if broken_shell(trace.read_text())]
    if broken:
        sys.exit(f"The sandbox's shell did not work in {', '.join(broken)}, so nothing is recorded.")
    ran = {}
    for case in result["cases"]:
        arm = case["arms"]["with"]
        ran[case["name"]] = {"passes": sum(run["passed"] and not run["error"] for run in arm), "runs": len(arm)}
    return {
        "hash": ran_with,
        "model": result["suite"]["modelOverride"],
        "claudeVersion": result["claudeVersion"],
        "cases": ran,
    }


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

    out = ROOT / "evals" / "results" / "latest"
    shutil.rmtree(out, ignore_errors=True)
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
    if options.case:
        command += ["--case", options.case]
    command += more
    whole = not (options.case or options.runs or more)
    env = environment(os.environ)
    temp = temp_folder(tempfile.gettempdir(), pathlib.Path.home())
    if temp:
        env["TMPDIR"] = temp
    before = words_hash(ROOT)
    code = subprocess.run(command, env=env).returncode
    try:
        result = json.loads((out / "aggregate-result.json").read_text())
    except (OSError, ValueError) as error:
        sys.exit(f"claude plugin eval left no result (exit {code}): {error}")
    traces = keep_traces(result, out, "--keep-temp" in more)
    if temp and "--keep-temp" not in more:
        discard(pathlib.Path(temp))
    if whole:
        new = record(ROOT, result, before, traces)
        (ROOT / "evals" / "result.json").write_text(json.dumps(new, indent=2) + "\n")
    sys.exit(code)


if __name__ == "__main__":
    main()
