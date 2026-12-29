"""What the shipped book.sh makes of each case of R12: "command ; passage ; ...", where a passage is its sources, such
as "2-3 =ab.-c.=d". The answer says whether the book is recorded as current, and where each passage's lines are today.
"""

import re
import subprocess

from shipped import CLEAN, answer, script
from project import Project
from test_onboard import BOOK, chapter, passage


def texts(steps):
    """The file when the passage was written, and today. A letter is a line."""
    old = "".join(re.sub(r"\+.*", "", step).lstrip("=-") for step in steps.split("."))
    new = "".join(step[1:] if step[0] in "=+" else step.partition("+")[2] for step in steps.split("."))
    return "".join(f"{line}\n" for line in old), "".join(f"{line}\n" for line in new)


def judge(case):
    command, *passages = case.split(" ; ")
    names, before, today = {}, {".gitattributes": "*.unshown -diff\n"}, {}
    sources = []
    for one in passages:
        sources.append([])
        for source in [] if one == "no source" else one.split(" , "):
            lines, file = source.split()
            name = names.setdefault(file, f"file{len(names)}.{'unshown' if file == 'unshown' else 'txt'}")
            sources[-1].append((name, lines))
            before[name], today[name] = {
                "gone": ("a\nb\nc\n", None), "never": (None, "a\nb\nc\n"), "unshown": ("a\nb\nc\n", "a\nb\nd\n"),
            }.get(file) or texts(file)
    with Project({name: text for name, text in before.items() if text is not None}) as project:
        written = project.git("rev-parse", "HEAD").strip()

        def book(*args):
            subprocess.run(["sh", script("book.sh"), *args], cwd=project.path, env=CLEAN, capture_output=True)

        page = chapter("one", *(
            passage(f"p{number}", "; ".join(f"{name}:{lines}" for name, lines in named), commit=written)
            for number, named in enumerate(sources)))
        settings = "title=A book\n" + ("" if command == "first-build" else f"current={written}\n")
        # With Mermaid there, no case fetches it.
        project.write({f"{BOOK}/chapters/01-one.html": page, f"{BOOK}/book.txt": settings, f"{BOOK}/mermaid.min.js": "1\n",
                       ".git/info/exclude": f"/{BOOK}/\n"})
        for name, text in today.items():
            if text is None:
                (project.path / name).unlink()
        project.commit({"later.txt": "1\n"} | {name: text for name, text in today.items() if text is not None})
        if command == "done":
            book("update")
        book(command.removeprefix("first-").removesuffix("-without-update"))
        now = project.git("rev-parse", "HEAD").strip()
        recorded = f"current={now}" in (project.path / BOOK / "book.txt").read_text().splitlines()
        # A command that refused writes no page, and "open" writes one that says which passages are out of date.
        data = project.path / BOOK / "book-data.js"
        if not data.exists():
            book("open")
        data = data.read_text() if data.exists() else ""
    out, moved = data.partition("}, out: {")[2].partition("}, today: {")[::2]
    moved = dict(re.findall(r'^"[0-9a-f]+ (.+)": "(\d+-\d+)",$', moved, re.M))
    places = [
        "out" if not data or f'"p{number}": ' in out else ",".join(moved.get(f"{name}:{lines}", "?") for name, lines in named)
        for number, named in enumerate(sources)]
    return " ".join(["recorded:" if recorded else "not recorded:", *places])


answer(judge)
