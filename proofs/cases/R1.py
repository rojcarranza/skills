"""Whether the shipped workflow accepts each case of R1: "what main has // what the change does with the documents // file ;
file". It runs the workflow's own steps on that pull request. Lean is the stand-in of shipped.py.
"""

import tempfile

from shipped import answer, with_tools
from project import APPROVED, CHECK, DRAFT, Project, documents, run_workflow

NAMES = [("docs/PRD.md", "docs/internal/prd.md"), ("docs/ARCHITECTURE.md", "docs/internal/architecture.md"),
         ("docs/BUILD-PLAN.md", "docs/internal/build-plan.md")]
SMALL = (f"# Vision\n\n{APPROVED}Size: small\n\n## Rules to prove\n\nNone: it only prints a date.\n\n"
         "## Pieces\n\n| Done | # | Piece | Rules |\n|---|---|---|---|\n| [ ] | 1 | Print it | none |\n")
TEXTS = documents()


def written(small, states):
    """The files of these states: the vision's, then for each other document its state in docs/ and in docs/internal/."""
    vision, *others = states
    files = {}
    for name, text, state in [("VISION.md", SMALL if small else TEXTS["VISION.md"], vision),
                              *((name, TEXTS[pair[0]], state) for pair, both in zip(NAMES, others) for name, state in zip(pair, both))]:
        if state != "missing":
            files[name] = text if state == "approved" else text.replace(APPROVED, DRAFT)
    return files


def both(word):
    docs = [part for part in word.split("+") if not part.startswith("inside-")]
    inside = [part.removeprefix("inside-") for part in word.split("+") if part.startswith("inside-")]
    return (docs or ["missing"])[0], (inside or ["missing"])[0]


def approved_all(small, others):
    return ["approved", *(others if small else [("missing", "approved") if inside != "missing" else ("approved", "missing") for _, inside in others])]


def judge(case):
    main, how, files = case.split(" // ")
    size, vision, *others = main.split()
    small, others = size == "small", [both(word) for word in others]
    began = written(small, [vision, *others])
    moved = [("missing", inside if inside != "missing" else docs) for docs, inside in others]
    after = {
        "keeps": [vision, *others], "approved-since": [vision, *others], "moves": [vision, *moved],
        "settles": [vision, *(there if "missing" in here else there_moved for here, there, there_moved in zip(others, others, moved))],
        "approves": approved_all(small, others),
    }[how]
    brings = written(small, after)
    names = files.split(" ; ")
    for name in names:
        brings[name] = "2\n"
    # It finishes a piece, so that nothing but the approvals holds it back.
    for name in ("VISION.md", *NAMES[2]):
        if name in brings:
            brings[name] = brings[name].replace("| [ ] | 1 |", "| [x] | 1 |")
    with Project({**CHECK, **began}) as project, tempfile.TemporaryDirectory() as tools:
        project.branch({**{name: None for name in began if name not in brings}, **brings})
        if how == "approved-since":
            project.git("switch", "-q", "main")
            project.commit({**written(small, approved_all(small, others)), "docs/later.md": "1\n"})
            project.git("switch", "-q", "change")
        accepted, said = run_workflow(project, {**with_tools(tools, "proofs.sh"), "NEW_PROJECT_TOOLS": tools})
    if not accepted and "Refused:" not in said and "plan-first:" not in said:
        return f"neither: {said!r}"
    return "accepted" if accepted else "refused"


answer(judge)
