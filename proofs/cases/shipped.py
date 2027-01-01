"""What the cases of several rules share: each case runs a shipped script on a throwaway project, four at once."""

import concurrent.futures
import os
import pathlib
import re
import sys

sys.path.insert(0, "tests")
# The check that runs these cases exports settings of its own, which must reach no case. project.py takes the
# environment as it finds it.
for name in list(os.environ):
    if name.startswith(("NEW_PROJECT_", "VERIFY_", "ONBOARD_", "GITHUB_", "LEAN", "LAKE", "JAVA")):
        del os.environ[name]

from project import ROOT  # noqa: E402


def script(name):
    return str(next((ROOT / "skills").glob(f"*/scripts/{name}")))


# Lean and Java, so that each part of a check can fail alone. They read in the project's files how they have to end.
LAKE = """[ "$1 $2" != "env env" ] || { shift 3; set -- env "$@"; }
rule=${2#+Rules.}
case "$*" in
  "env true") ;;
  "build "*) ! grep -q "proof failed" "Rules/$rule.lean" ;;
  "env leanchecker "*) ! grep -q "kernel failed" "Rules/${3#Rules.}.lean" ;;
  "env lean --run "*/Audit.lean*)
    if grep -q "audit failed" "Rules/$5.lean"; then echo "bad the proof is unfinished (sorry)"; exit 1; fi
    echo "ok no axiom" ;;
  "env lean --run cases/"*) ! grep -q "reader failed" "$4" && cat ;;
  *) echo "nobody asks Lean this: $*" >&2; exit 9 ;;
esac
"""
# TLC runs in a folder with the setup as run.cfg, beside the specs.
JAVA = """case "$*" in
  -version) ;;
  --list-modules) ;;
  *-metadir*)
    if grep -q "breaks the rule" run.cfg; then echo "Error: Invariant $(sed -n 's/^INVARIANT //p' run.cfg) is violated."; exit 12; fi
    echo "Model checking completed. No error has been found."
    echo "40 states generated, $(sed -n 's/^states //p' run.cfg) distinct states found, 0 states left on queue." ;;
  *) echo "nobody asks Java this: $*" >&2; exit 9 ;;
esac
"""


def files_of(rule, tool, state):
    """The files of one rule's check. A part that is not named in `state` succeeds."""

    def script_of(part, good):
        return {"succeeded": good, "failed": "echo no; exit 1\n", "missing": None}[state.get(part, "succeeded")]

    if tool == "lean":
        words = "".join(f"-- {part} failed\n" for part in ("proof", "audit", "kernel") if state.get(part) == "failed")
        program = {"succeeded": "cat\n", "failed": "sed 's/two/three/'\n", "missing": "head -1\n"}[state.get("agreement", "succeeded")]
        return {
            f"proofs/Rules/{rule}.lean": None if state.get("proof") == "missing" else f"theorem {rule} : True := trivial\n{words}",
            f"proofs/cases/{rule}.txt": {"succeeded": "one\ntwo\n", "failed": "\n", "missing": None}[state.get("cases", "succeeded")],
            f"proofs/cases/{rule}.lean": {
                "succeeded": f"import Rules.{rule}\n", "failed": f"import Rules.{rule}\n-- reader failed\n", "missing": None,
            }[state.get("reader", "succeeded")],
            f"proofs/cases/{rule}.sh": script_of("program", program),
        }
    if tool == "tla":
        steps = "states " + ("1" if "steps" in state else "19")
        held = f"\\* Spec: {rule}.tla\nINVARIANT {rule}\n{steps}\n"
        return {
            f"proofs/tla/{rule}.cfg": {
                "succeeded": held, "failed": held + "breaks the rule\n", "missing": None}[state.get("config", "succeeded")],
            f"proofs/tla/{rule}.broken.cfg": {
                "succeeded": held + "breaks the rule\n", "failed": held, "missing": None}[state.get("broken", "succeeded")],
            # A spec that TLC cannot read is one that the setup does not hold in.
            f"proofs/tla/{rule}.tla": None if state.get("spec") == "missing" else f"{rule} == TRUE\n",
            f"proofs/cases/{rule}.sh": script_of("replay", "exit 0\n"),
        }
    if tool == "test":
        return {f"proofs/cases/{rule}.sh": script_of("script", "exit 0\n")}
    saw = {"succeeded": 'echo saw >"$VERIFY_EVIDENCE/seen.txt"\n', "failed": ': >"$VERIFY_EVIDENCE/seen.txt"\n', "missing": "exit 0\n"}
    files = {f"proofs/cases/{rule}.sh": script_of("script", saw[state.get("evidence", "succeeded")]),
             "proofs/run/health.sh": script_of("health", "exit 0\n")}
    if tool == "launched":
        files["proofs/run/launch.sh"] = script_of("launch", "exit 0\n")
        files["proofs/run/cleanup.sh"] = script_of("cleanup", "exit 0\n")
    return files


def with_tools(folder, name):
    """The settings with which the check of this name finds the stand-ins, which it gets in this folder."""
    folder = pathlib.Path(folder)
    for program, text in {"lake": LAKE, "java": JAVA}.items():
        (folder / program).write_text("#!/bin/sh\n" + text)
        (folder / program).chmod(0o755)
    version = re.search(r"^TLA_VERSION=(.*)$", open(script(name)).read(), re.M)[1]
    (folder / f"tla2tools-{version}.jar").touch()
    return {"PATH": f"{folder}{os.pathsep}{os.environ['PATH']}"}


# What else a line of a document can be. A broken one hides rows that nobody meant to hide, or rows that GitHub draws.
LINES = {
    "broken-comment": "<!-- later",
    "broken-comment-in-text": "\nLater: <!-- maybe\n",
    "broken-comment-in-row": "| R8 | It always holds. <!-- maybe | Lean |",
    "broken-code": "\n```text",
    "broken-by-an-arrow": "<!-- later\n\n```mermaid\nflowchart LR\n  A --> B\n```",
    "none": "\nNone: it is a page of words alone.",
    "other-empty": "",
    "other-text": "\nWords of the owner.",
    "other-heading": "### Later",
    "other-comment": "<!-- a word to the reader -->",
    "other-row-in-a-comment": "<!--\n| R9 | It always holds. | Lean |\n-->",
    "other-row-in-code": "\n```text\n| R9 | It always holds. | Lean |\n```",
    "other-line-across": "|---|---|---|---|",
    "nothing": "",
}


def text_of(status, title, header, lines):
    lines = [header if line == "header" else LINES.get(line, line.removeprefix("under ")) for line in lines.split(" ; ")]
    return f"# Shop\n\n{status}\n## {title}\n\n" + "\n".join(lines) + "\n"


def answer(judge):
    """One line for each case on standard input, in their order."""
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for said in pool.map(judge, sys.stdin.read().splitlines()):
            print(said)
