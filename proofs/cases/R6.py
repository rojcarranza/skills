"""How the shipped guard ends on each case of R6: "what is found // design before // plan before // design after // plan after",
where "same" is as before.
"""

import shutil
import subprocess

from shipped import answer, script, text_of
from project import APPROVED, CHECK, DRAFT, ENV, OLD_CODE, Project, documents

DESIGN, PLAN = "docs/ARCHITECTURE.md", "docs/BUILD-PLAN.md"
JOINED = {"joined": "Joined: 2026-12-27\n", "joined-badly": "Joined: last week\n"}


def judge(case):
    found, design, plan, new_design, new_plan = case.split(" // ")
    found = found.split()

    def side(name, design, plan):
        """The documents before or after the change."""
        status = DRAFT if f"draft-{name}" in found else APPROVED
        files = documents() | {
            DESIGN: text_of(status if name == "after" else APPROVED, "Rules to prove", "| Rule | In plain words | Tool | Covers |", design),
            PLAN: text_of(status, "Pieces", "| Done | # | Piece | Rules |", plan),
        }
        for word, line in JOINED.items():
            if f"{word}-{name}" in found:
                files["VISION.md"] = files["VISION.md"].replace("Size: medium\n", f"Size: medium\n{line}")
        return files

    old = side("before", design, plan)
    new = side("after", design if new_design == "same" else new_design, plan if new_plan == "same" else new_plan)
    new["docs/notes.md"] = "1\n"
    if "code" in found:
        new["src/ui.py"] = "2\n"
    if "twice" in found:
        new["docs/internal/build-plan.md"] = new[PLAN]
    with Project({**OLD_CODE, **CHECK, **old}) as project:
        project.branch(new)
        if "unrelated" in found:
            project.git("switch", "-q", "--orphan", "other")
            project.commit({**OLD_CODE, **CHECK, **new})
        if "no-repository" in found:
            shutil.rmtree(project.path / ".git")
        base = [] if "no-base" in found else ["0" * 40 if "no-such-base" in found else "main"]
        done = subprocess.run(
            ["sh", script("plan-first.sh"), "guard", *base], cwd=project.path, capture_output=True, text=True,
            env={**ENV, "GIT_CEILING_DIRECTORIES": str(project.path.parent)},
        )
    # Exit 2 says that it could not judge, which is no pass either.
    return {0: "passes", 1: "refuses", 2: "refuses"}.get(done.returncode, f"ends with {done.returncode}: {done.stderr!r}")


answer(judge)
