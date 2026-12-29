"""Whether the shipped workflow accepts each case of R4: "rule ; rule // file ; file". It runs the workflow's own steps on
a pull request into a project that joined with code. Lean is the stand-in of shipped.py.
"""

import tempfile

from shipped import answer, files_of, with_tools
from project import APPROVED, CHECK, Project, documents, run_workflow

DESIGN, PLAN = "docs/ARCHITECTURE.md", "docs/BUILD-PLAN.md"


def judge(case):
    rules, files = (part.split(" ; ") for part in case.split(" // "))
    old, new = {**documents(), **CHECK}, {}
    old["VISION.md"] = old["VISION.md"].replace("Size: medium\n", "Size: medium\nJoined: 2026-12-27\n")
    old |= {"proofs/lakefile.toml": 'name = "proofs"\n[[lean_lib]]\nname = "Rules"\nglobs = ["Rules.+"]\n',
            "proofs/lean-toolchain": "pinned\n"}
    design = ["", ""]
    plan = ["", ""]
    for number, words in enumerate(rules, 1):
        state, _, paths = words.partition(" ")
        proof = paths.split(" ")[0]
        if proof in ("complete", "failing"):
            paths = paths.partition(" ")[2]
            proofs = files_of(f"R{number}", "lean", {"proof": "failed"} if proof == "failing" else {})
            (old if state == "done-before" else new).update(proofs)
        before, _, after = paths.partition(" => ")
        for at, covers in enumerate((before, after or before)):
            design[at] += f"| R{number} | It always holds. | Lean | {covers} |\n"
            done = state == "done-before" or (at == 1 and state == "done")
            plan[at] += f"| [{'x' if done else ' '}] | {number} | Build it | R{number} |\n"
    for at, side in enumerate((old, new)):
        side[DESIGN] = f"# Design\n\n{APPROVED}\n## Rules to prove\n\n| Rule | In plain words | Tool | Covers |\n|---|---|---|---|\n{design[at]}"
        side[PLAN] = f"# Plan\n\n{APPROVED}\n## Pieces\n\n| Done | # | Piece | Rules |\n|---|---|---|---|\n{plan[at]}"
    for file in files:
        name, _, state = file.rpartition(" ")
        if state != "added":
            old[name] = "1\n"
        if state != "kept":
            new[name] = None if state == "removed" else "2\n"
    with Project(old) as project, tempfile.TemporaryDirectory() as tools:
        project.branch(new)
        accepted, said = run_workflow(project, {**with_tools(tools, "proofs.sh"), "NEW_PROJECT_TOOLS": tools})
    if not accepted and "Refused:" not in said:
        return f"neither: {said!r}"
    return "accepted" if accepted else "refused"


answer(judge)
