"""How the shipped check.sh ends on each case of R8: "what is found ; what is asked ; line of the list ; ...".

Every rule that is run here has the tool Test, so no case needs Lean or Java.
"""

import re
import shutil
import subprocess
import tempfile

from shipped import CLEAN, answer, script
from project import Project

HEADER = "| Rule | In plain words | Tool | Covers | Checked |"
# Ways to write a line that a reader takes for a row or for part of one, and lines nobody does.
LOST = {
    "lost-first-bar": "R9 | It holds. | Test | a.sh | - |",
    "lost-indented": "  R9 | It holds. | Test | a.sh | - |",
    "lost-in-a-list": "\n- R9 | It holds. | Test | a.sh | - |",
    "lost-text-below": "It holds on Sundays too.",
}
OTHER = {
    "other-empty": "",
    "other-text": "\nWords of the owner.",
    "other-heading": "## Later",
    "other-comment": "<!-- a word to the reader -->",
    "other-line-across": "|---|---|---|---|---|",
}


def judge(case):
    found, asked, *lines = case.split(" ; ")
    found = found.split()
    names = set(re.findall(r"^\| *(R\d+) *\|", "\n".join(lines), re.M))
    files = {name: "1\n" for name in ("a.sh", "fails.sh", "edited.sh")}
    files |= {f"proofs/cases/{name}.sh": "exit 0\n" for name in names}
    for name in re.findall(r"^\| *(R\d+) *\|[^|]*\|[^|]*\| *fails\.sh *\|", "\n".join(lines), re.M):
        files[f"proofs/cases/{name}.sh"] = "exit 1\n"
    for word in found:
        if word.startswith("proof-of-"):
            files[f"proofs/cases/{word.removeprefix('proof-of-')}.sh"] = "exit 0\n"
    with Project(files) as project, tempfile.TemporaryDirectory() as outside:
        checked = project.git("rev-parse", "HEAD").strip()
        project.commit({"edited.sh": "2\n"})
        if "no-list" not in found:
            text = [*([] if "bare" in found else [HEADER]), *({**LOST, **OTHER}.get(line, line) for line in lines)]
            project.write({"proofs/RULES.md": "\n".join(text).replace("aaaaaaa", checked) + "\n"})
        if "no-repository" in found:
            shutil.rmtree(project.path / ".git")
        if "outside" in found:
            shutil.move(project.path / "proofs", f"{outside}/proofs")
            (project.path / "proofs").symlink_to(f"{outside}/proofs")
        done = subprocess.run(
            ["sh", script("check.sh"), *([] if asked == "all" else asked.split())], cwd=project.path, capture_output=True,
            text=True, env={**CLEAN, "GIT_CEILING_DIRECTORIES": str(project.path.parent)},
        )
    return {0: "passes", 1: "refuses", 2: "stops"}.get(done.returncode, f"ends with {done.returncode}: {done.stderr}")


answer(judge)
