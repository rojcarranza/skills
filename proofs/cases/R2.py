"""Whether the shipped workflow accepts each case of R2: "the design on main // the design with the change // file ; file".
It runs the workflow's own steps on that pull request. Lean and TLC are the stand-ins of shipped.py.
"""

import tempfile

from shipped import answer, with_tools
from project import APPROVED, CHECK, Project, documents, run_workflow

PLACES = {"docs": [("docs/ARCHITECTURE.md", "docs/BUILD-PLAN.md")], "vision": [("VISION.md", "VISION.md")],
          "inside": [("docs/internal/architecture.md", "docs/internal/build-plan.md")]}
PLACES["both"] = PLACES["docs"] + PLACES["inside"]


def written(design, named, done):
    """The documents with this list of rules. The plan names only rules the change keeps, so that no piece speaks for one
    that is gone."""
    place, *rules = design.split(" ; ")
    files = documents()
    del files["docs/ARCHITECTURE.md"], files["docs/BUILD-PLAN.md"]
    table = "| Rule | In plain words | Tool |\n|---|---|---|\n"
    for rule in rules:
        name, _, words = rule.partition(" ")
        tool, _, words = words.partition(" ")
        table += f"| {name} | {words} | {tool} |\n"
    table = "None: it has no logic.\n" if rules == ["no rule"] else table
    pieces = f"| Done | # | Piece | Rules |\n|---|---|---|---|\n| [{done}] | 1 | Build it | none |\n"
    pieces += "".join(f"| [ ] | {number} | Prove it | {name} |\n" for number, name in enumerate(named, 2))
    for design, plan in PLACES[place]:
        head = f"# Shop\n\n{APPROVED}" + ("Size: small\n" if place == "vision" else "")
        rules, plan_text = f"\n## Rules to prove\n\n{table}", f"\n## Pieces\n\n{pieces}"
        if design == plan:
            files = {design: head + rules + plan_text}
        else:
            files |= {design: head + rules, plan: head + plan_text}
    return files


def judge(case):
    before, after, touched = case.split(" // ")
    named = [rule.split()[0] for rule in after.split(" ; ")[1:] if rule != "no rule"]
    old, new = written(before, named, " "), written(after, named, "x")
    with Project({**CHECK, **old}) as project, tempfile.TemporaryDirectory() as tools:
        project.branch({**{name: None for name in old if name not in new}, **new, **{name: "2\n" for name in touched.split(" ; ")}})
        accepted, said = run_workflow(project, {**with_tools(tools, "proofs.sh"), "NEW_PROJECT_TOOLS": tools})
    if not accepted and "Refused:" not in said and "plan-first:" not in said:
        return f"neither: {said!r}"
    return "accepted" if accepted else "refused"


answer(judge)
