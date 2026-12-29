"""How "book.sh build" ends on each case of R11: chapters split by " || ", each with its faults and passages, such as
"with a script ; new a.txt:1-4 > a.txt:2=x", which is a passage from four lines that shows the second.
"""

import html
import shutil
import subprocess

from shipped import CLEAN, answer, script
from project import Project
from test_onboard import BOOK, chapter, passage

WORD = ' data-word="till" data-short="Where money goes" data-since="{commit}"'
WHY = '<p class="why" data-kind="stated">Its reason.</p>'
# What each fault does to a page: it puts one text in the place of another, once.
FAULTS = {
    "a script": ("Plain words.", '<script>go()</script>'),
    "a style": ("<p>", '<p style="color: red">'),
    "a picture": ("Plain words.", '<img src="a.png">'),
    "a handler": ("<p>", '<p onclick="go()">'),
    "a script link": ("Plain words.", '<a href="javascript:go()">Go</a>'),
    "half a tag": ("Plain words.", "Plain <b words."),
    "text of its own": ("</article>", "<p>Out of nowhere.</p>\n</article>"),
    "a second article": ("</article>", '</article>\n<article class="chapter" id="two" data-title="Two">\n</article>'),
    "no article": ('<article class="chapter" id="chapter0" data-title="A title">\n', ""),
    "no first line": ("<!-- chapter -->\n", ""),
    "no last line": ("<!-- /chapter -->\n", ""),
    "an open passage": ("</section>\n", ""),
    "a bad id": (' id="p0-0"', ' id="P 0"'),
    "an id used twice": (' id="p0-0"', ' id="chapter0"'),
    "no kind": (' data-kind="stated"', ""),
    "another kind": (' data-kind="stated"', ' data-kind="guessed"'),
    "no commit": (' data-commit="new"', ""),
    "a word nobody explains": ("Plain words.", '<dfn data-word="ghost">ghost</dfn>'),
    "a word without its commit": (' data-kind="stated">\n', ' data-kind="stated" data-word="till" data-short="Money">\n' + WHY),
    "a word without its meaning": (' data-kind="stated">\n', ' data-kind="stated" data-word="till" data-since="aaaaaaa">\n' + WHY),
    "a word without its reason": (
        ' data-kind="stated">\n', ' data-kind="stated" data-word="till" data-short="Money" data-since="aaaaaaa">\n'),
    "a tag inside code": ("<p>Plain words.</p>", '<pre data-quote="a.txt:1"><b>a</b></pre>'),
    "a tag inside a diagram": ("<p>Plain words.</p>", '<pre class="diagram">a --> <b>b</b></pre>'),
    "code of no place": ("<p>Plain words.</p>", "<pre>a</pre>"),
}


def lines(letters):
    return "".join(f"{letter}\n" for letter in letters)


def page(number, text):
    parts = [part for part in text.split(" ; ") if part != "nothing"]
    passages = []
    for at, part in enumerate(part for part in parts if not part.startswith("with ")):
        named, *quotes = part.split(" > ")
        commit, _, sources = named.partition(" ")
        body = "<p>Plain words.</p>"
        for quote in quotes:
            place, _, shown = quote.partition("=")
            body += f'\n<pre data-quote="{place}">{html.escape(lines(shown).removesuffix(chr(10)))}</pre>'
        passages.append(passage(f"p{number}-{at}", "; ".join(sources.split(", ")), body, commit=commit))
    whole = chapter(f"chapter{number}", *passages)
    for part in parts:
        if part.startswith("with "):
            old, new = FAULTS[part.removeprefix("with ")]
            if old not in whole:
                raise SystemExit(f"{part} changes nothing")
            whole = whole.replace(old, new, 1)
    return whole


def judge(case):
    with Project({"a.txt": lines("abc")}) as project:
        older = project.git("rev-parse", "HEAD").strip()
        project.commit({"a.txt": lines("axcd"), "b.txt": lines("e<&f"), "part: two.txt": lines("gh"),
                        "picture": "\0\n", "folder/a.txt": "a\n"})
        if case != "no book":
            chapters = {f"{BOOK}/chapters/{number:02}.html": page(number, text).replace("aaaaaaa", older)
                        for number, text in enumerate([] if case.startswith("no ") else case.split(" || "))}
            # With Mermaid there, no case fetches it.
            project.write({f"{BOOK}/book.txt": "title=A book\n", f"{BOOK}/mermaid.min.js": "1\n"} | chapters)
        if case == "no repository":
            shutil.rmtree(project.path / ".git")
        if case == "no commit":
            project.git("checkout", "-q", "--orphan", "empty")
        env = {**CLEAN, "GIT_CEILING_DIRECTORIES": str(project.path.parent)}
        done = subprocess.run(["sh", script("book.sh"), "build"], cwd=project.path, env=env, capture_output=True, text=True)
        built = (project.path / BOOK / "index.html").exists()
    if built != (done.returncode == 0):
        return f"ends with {done.returncode}, and index.html is {'there' if built else 'missing'}"
    return {0: "passes", 1: "refuses", 2: "stops"}.get(done.returncode, f"ends with {done.returncode}: {done.stderr}")


answer(judge)
