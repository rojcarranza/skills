"""How the shipped proofs.sh ends on each case of R7: "what is found // what is asked // lines of the design // lines of
the build plan". Lean is the stand-in of shipped.py.
"""

import pathlib
import shutil
import subprocess
import tempfile

from shipped import answer, files_of, script, with_tools
from project import APPROVED, DRAFT, ENV, Project, documents

DESIGN, PLAN = "docs/ARCHITECTURE.md", "docs/BUILD-PLAN.md"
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


def judge(case):
    found, asked, design, plan = case.split(" // ")
    found = found.split()
    files = documents() | {
        DESIGN: text_of(DRAFT if "draft" in found else APPROVED, "Rules to prove", "| Rule | In plain words | Tool |", design),
        PLAN: text_of(APPROVED, "Pieces", "| Done | # | Piece | Rules |", plan),
        "proofs/lakefile.toml": 'name = "proofs"\n[[lean_lib]]\nname = "Rules"\nglobs = ["Rules.+"]\n',
        "proofs/lean-toolchain": "pinned\n",
    }
    if {"other-text", "not-here"} & set(found):
        files["proofs/cases/helper.sh"] = "# $Id$\n"
        files[".gitattributes"] = "proofs/cases/helper.sh ident\n"
    if "no-design" in found:
        del files[DESIGN]
    if "no-plan" in found:
        del files[PLAN]
    for word in found:
        if word.startswith(("proved-", "fails-")):
            how, name = word.split("-")
            files |= files_of(name, "lean", {"proof": "failed"} if how == "fails" else {})
    with Project(files) as project, tempfile.TemporaryDirectory() as tools, tempfile.TemporaryDirectory() as outside:
        env = {**ENV, **with_tools(tools, "proofs.sh"), "NEW_PROJECT_TOOLS": tools,
               "GIT_CEILING_DIRECTORIES": str(project.path.parent)}
        if "commit" in found:
            env["NEW_PROJECT_PLAN"] = project.git("rev-parse", "HEAD").strip()
            # The rules and pieces have to come from the commit, so the files say something else.
            project.write({name: "<!-- never closed\n" for name in (DESIGN, PLAN) if name in files})
        if "no-such-commit" in found:
            env["NEW_PROJECT_PLAN"] = "0" * 40
        if "uncommitted" in found:
            project.write({"proofs/Rules/Made.lean": "theorem Made : True := trivial\n"})
        if "other-text" in found:
            (project.path / "proofs/cases/helper.sh").unlink()
            project.git("checkout", "-q", "--", "proofs/cases/helper.sh")
        if "not-here" in found:
            (project.path / "proofs/cases/helper.sh").unlink()
        if "unlistable" in found:
            # Not a link that leads to itself: macOS's find lists that without an error.
            (project.path / "proofs/tla").mkdir(parents=True)
            (project.path / "proofs/tla").chmod(0o300)
        if "no-repository" in found:
            shutil.rmtree(project.path / ".git")
        if "outside" in found:
            shutil.move(project.path / "proofs", pathlib.Path(outside) / "proofs")
            (project.path / "proofs").symlink_to(pathlib.Path(outside) / "proofs")
        args = {"all": [], "an-empty-word": [""]}.get(asked, asked.split())
        done = subprocess.run(
            ["sh", script("proofs.sh"), *(["--fresh"] if "fresh" in found else []), *args], cwd=project.path, env=env,
            capture_output=True, text=True,
        )
        if "unlistable" in found:
            (project.path / "proofs/tla").chmod(0o700)
    return {0: "passes", 1: "refuses", 2: "stops"}.get(done.returncode, f"ends with {done.returncode}: {done.stderr!r}")


answer(judge)
