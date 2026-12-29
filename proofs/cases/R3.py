"""Whether the shipped workflow accepts each case of R3: "rule ; rule // piece ; piece". It runs the workflow's own steps
on a pull request that brings the pieces and the proofs. Lean and TLC are the stand-ins of shipped.py.
"""

import tempfile

from shipped import answer, files_of, with_tools
from project import APPROVED, CHECK, Project, documents, run_workflow

DESIGN, PLAN = "docs/ARCHITECTURE.md", "docs/BUILD-PLAN.md"


def judge(case):
    rules, pieces = (part.split(" ; ") for part in case.split(" // "))
    files = {"proofs/lakefile.toml": 'name = "proofs"\n[[lean_lib]]\nname = "Rules"\nglobs = ["Rules.+"]\n',
             "proofs/lean-toolchain": "pinned\n"}
    design = "| Rule | In plain words | Tool |\n|---|---|---|\n"
    for number, words in enumerate(rules, 1):
        tool, *states = words.split()
        design += f"| R{number} | It always holds. | {'Lean' if tool == 'lean' else 'TLA+'} |\n"
        files |= files_of(f"R{number}", tool, dict(state.split("=") for state in states))
    plan = "| Done | # | Piece | Rules |\n|---|---|---|---|\n"
    for number, words in enumerate(pieces, 1):
        state, *named = words.split()
        plan += f"| [{'x' if state == 'done' else ' '}] | {number} | Build it | {', '.join(named)} |\n"
    files |= {DESIGN: f"# Design\n\n{APPROVED}\n## Rules to prove\n\n{design}", PLAN: f"# Plan\n\n{APPROVED}\n## Pieces\n\n{plan}"}
    with Project({**documents(), **CHECK}) as project, tempfile.TemporaryDirectory() as tools:
        project.branch({name: text for name, text in files.items() if text is not None})
        accepted, said = run_workflow(project, {**with_tools(tools, "proofs.sh"), "NEW_PROJECT_TOOLS": tools})
    if not accepted and "Refused:" not in said:
        return f"neither: {said!r}"
    return "accepted" if accepted else "refused"


answer(judge)
