"""What the shipped check.sh says of each case of R10: a line names each rule asked for by its tool, with every part
of its check that is missing or fails.

Lean, Java and the TLA+ tools are the stand-ins of shipped.py, so that each part can fail alone.
tests/test_verify_code.py runs the real ones.
"""

import re
import subprocess
import tempfile

from shipped import answer, files_of, script, with_tools
from project import ENV, Project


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
        env = {**ENV, **with_tools(folder, "check.sh"), "VERIFY_TOOLS": folder}
        done = subprocess.run(["sh", script("check.sh")], cwd=project.path, env=env, capture_output=True, text=True)
    rules = re.findall(r"^(ok|REFUSED) +R\d+ ", done.stdout, re.M)
    return " ".join([*rules, "->", "passes" if done.returncode == 0 else "does not pass"])


answer(judge)
