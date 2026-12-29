"""Whether the shipped workflow accepts each case of R5: "what the main branch has // what the pull request brings". It
runs the workflow's own steps on that pull request, with the scripts of the main branch or of the pull request.
"""

import tempfile

from shipped import answer, with_tools
from project import APPROVED, CHECK, DRAFT, OLD_CODE, Project, joined_documents, run_workflow

PLAN = "docs/BUILD-PLAN.md"
JOINED = "Joined: 2026-12-27\n"
SCRIPTS = {"plan-first": "scripts/plan-first.sh", "proofs": "scripts/proofs.sh"}


def documents(approved, joined, done=()):
    files = joined_documents(APPROVED if approved else DRAFT)
    if not joined:
        files["VISION.md"] = files["VISION.md"].replace(JOINED, "")
    for piece in done:
        files[PLAN] = files[PLAN].replace(f"| [ ] | {piece} |", f"| [x] | {piece} |")
    return files


def judge(case):
    has, brings = (part.split() for part in case.split(" // "))
    approved, joined = "approved" in has, "joined" in has
    check = {name: text for name, text in CHECK.items()
             if not any(f"no-{script}" in has and name == path for script, path in SCRIPTS.items())}
    done = [piece for piece, word in ((1, "finishes"), (2, "claims")) if word in brings]
    change = {**CHECK, **documents(approved or "approves" in brings, joined or "joins" in brings, done)}
    if "code" in brings:
        change["src/ui.py"] = "2\n"
    if "owed-code" in brings:
        change["src/refund.py"] = "2\n"
    for script, path in SCRIPTS.items():
        for word, says in (("yes", "exit 0\n"), ("no", "exit 1\n")):
            if f"{script}-says-{word}" in brings:
                change[path] = says
    with Project({**OLD_CODE, **check, **documents(approved, joined)}) as project, tempfile.TemporaryDirectory() as tools:
        project.branch(change)
        if "approved-since" in has:
            project.git("switch", "-q", "main")
            # With the same files the two commits could be one, when they are made in the same second.
            project.commit({**documents(True, joined), "docs/later.md": "1\n"})
            project.git("switch", "-q", "change")
        accepted, said = run_workflow(project, {**with_tools(tools, "proofs.sh"), "NEW_PROJECT_TOOLS": tools})
    if not accepted and "says-no" not in case and "Refused:" not in said and "plan-first:" not in said:
        return f"neither: {said!r}"
    return "accepted" if accepted else "refused"


answer(judge)
