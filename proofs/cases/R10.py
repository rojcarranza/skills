"""What the shipped check.sh says of each case of R10: a line names each rule asked for by its tool, with every part
of its check that is missing or fails.

Lean, Java and the TLA+ tools are stand-ins here, so that each part can fail alone. They read in the project's files
how they have to end. tests/test_verify_code.py runs the real ones.
"""

import re
import subprocess
import tempfile

from shipped import CLEAN, answer, script, with_programs
from project import Project

LAKE = """rule=${2#+Rules.}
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


def judge(case):
    rows, files = "", {"proofs/lean-toolchain": "pinned\n", "proofs/.gitignore": "/evidence/\n"}
    asked = case.split(" ; ") if case != "none" else []
    for number, words in enumerate(asked, 1):
        tool, *parts = words.split()
        state = dict(part.split("=") for part in parts if "=" in part)
        name = {"lean": "Lean", "tla": "TLA+", "run": "Run", "launched": "Run", "test": "Test"}[tool]
        rows += f"| R{number} | It holds. | {name} | app.sh | - |\n"
        files |= files_of(f"R{number}", tool, state)
        if "unread" in parts:
            files |= {f"proofs/tla/R{number}.cfg": "\n"} if tool == "lean" else {f"proofs/Rules/R{number}.lean": "\n"}
    files["proofs/RULES.md"] = f"| Rule | In plain words | Tool | Covers | Checked |\n|---|---|---|---|---|\n{rows}"
    with Project({name: text for name, text in files.items() if text is not None}) as project, tempfile.TemporaryDirectory() as folder:
        env = {**CLEAN, "PATH": with_programs(folder, {"lake": LAKE, "java": JAVA}), "VERIFY_TOOLS": folder}
        version = re.search(r"^TLA_VERSION=(.*)$", open(script("check.sh")).read(), re.M)[1]
        open(f"{folder}/tla2tools-{version}.jar", "w").close()
        done = subprocess.run(["sh", script("check.sh")], cwd=project.path, env=env, capture_output=True, text=True)
    rules = re.findall(r"^(ok|REFUSED) +R\d+ ", done.stdout, re.M)
    return " ".join([*rules, "->", "passes" if done.returncode == 0 else "does not pass"])


answer(judge)
