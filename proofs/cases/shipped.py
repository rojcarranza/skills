"""What the cases of several rules share: each case runs a shipped script on a throwaway project, four at once."""

import concurrent.futures
import os
import pathlib
import sys

sys.path.insert(0, "tests")

from project import ENV, ROOT  # noqa: E402

# The check that runs these cases exports settings of its own, and its answers must not change the cases'.
OWN = ("NEW_PROJECT_", "VERIFY_", "ONBOARD_", "GITHUB_", "LEAN", "LAKE", "JAVA")
CLEAN = {name: value for name, value in ENV.items() if not name.startswith(OWN)}


def script(name):
    return str(next((ROOT / "skills").glob(f"*/scripts/{name}")))


def with_programs(folder, programs):
    """The path with these programs, as shell scripts, ahead of the real ones."""
    folder = pathlib.Path(folder)
    for name, text in programs.items():
        (folder / name).write_text("#!/bin/sh\n" + text)
        (folder / name).chmod(0o755)
    return f"{folder}{os.pathsep}{os.environ['PATH']}"


def answer(judge):
    """One line for each case on standard input, in their order."""
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for said in pool.map(judge, sys.stdin.read().splitlines()):
            print(said)
