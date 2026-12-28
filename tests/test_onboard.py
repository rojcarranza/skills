"""The onboard skill's script: what it accepts, what it refuses, and the rules it keeps.

The rules come from the request for this skill: the book is honest about the code, says which
passages are out of date, and an update touches nothing else.
"""

import concurrent.futures
import html
import itertools
import json
import pathlib
import random
import re
import shlex
import shutil
import subprocess
import tempfile
import unittest

from project import ENV, ROOT, Project

SKILL = ROOT / "skills" / "onboard"
BOOK = "onboard-book"

ORDERS = """\
def take(order):
    if order.total < 0:
        raise ValueError("a total is never below zero")
    return save(order)


def refund(order, amount):
    return min(order.paid, amount)
"""
README = """\
# Shop

A web shop for one bakery.
Orders are kept in one file, because one person bakes.
"""


def passage(id, src, body="<p>Plain words.</p>", kind="stated", commit="new", more=""):
    return (
        f'<section class="passage" id="{id}" data-src="{src}" data-commit="{commit}" data-kind="{kind}"{more}>\n'
        f"{body}\n</section>\n"
    )


def chapter(id, *passages, title="A title"):
    return (
        f'<!doctype html>\n<html lang="en">\n<body>\n<main id="book">\n<!-- chapter -->\n'
        f'<article class="chapter" id="{id}" data-title="{title}">\n<h1>{title}</h1>\n'
        + "".join(passages)
        + "</article>\n<!-- /chapter -->\n</main>\n</body>\n</html>\n"
    )


def quote(where):
    return f'<pre data-quote="{where}"></pre>'


class Book(Project):
    """A project with a book. Mermaid is a stand-in file: these tests draw nothing."""

    def __init__(self, files):
        super().__init__(files)
        self.cache = pathlib.Path(tempfile.mkdtemp(prefix="onboard-cache-"))
        (self.cache / "mermaid-11.17.2.min.js").write_text("window.mermaid = undefined;\n")

    def __exit__(self, *_):
        super().__exit__()
        shutil.rmtree(self.cache, ignore_errors=True)

    def run(self, *args, path=None):
        env = {**ENV, "ONBOARD_CACHE": str(self.cache)}
        if path:
            env["PATH"] = f"{path}:{ENV['PATH']}"
        return subprocess.run(
            ["sh", str(SKILL / "scripts" / "book.sh"), *args], cwd=self.path, env=env, capture_output=True, text=True
        )

    def ok(self, *args):
        done = self.run(*args)
        if done.returncode:
            raise AssertionError(f"book.sh {args} refused:\n{done.stdout}{done.stderr}")
        return done.stdout

    def chapter(self, name):
        return self.path / BOOK / "chapters" / name

    def chapters(self, **chapters):
        for name, text in chapters.items():
            self.chapter(name.replace("_", "-") + ".html").write_text(text)

    def today(self):
        """Every passage source the script calls current, as (path, old lines) to today's lines."""
        text = (self.path / BOOK / "book-data.js").read_text()
        return {
            (path, old): new
            for path, old, new in re.findall(r'^"[0-9a-f]+ (.+):(\d+-\d+)": "(\d+-\d+)",$', text, re.M)
        }


def shop():
    book = Book({"shop/orders.py": ORDERS, "README.md": README})
    book.ok("start", "The shop book")
    book.chapters(
        **{
            "01_shop": chapter("shop", passage("shop-what", "README.md:3"), passage("shop-why", "README.md:4", kind="inferred")),
            "02_orders": chapter(
                "orders",
                passage("orders-take", "shop/orders.py:1-4", quote("shop/orders.py:2-3")),
                passage("orders-refund", "shop/orders.py:7-8", quote("shop/orders.py:7-8")),
            ),
        }
    )
    return book


class Building(unittest.TestCase):
    def test_a_quote_holds_the_real_lines(self):
        with shop() as book:
            book.ok("build")
            text = book.chapter("02-orders.html").read_text()
            self.assertIn(
                '<pre data-quote="shop/orders.py:2-3">    if order.total &lt; 0:\n'
                '        raise ValueError("a total is never below zero")</pre>',
                text,
            )
            self.assertNotIn('data-commit="new"', text)
            self.assertEqual(text.count(f'data-commit="{book.git("rev-parse", "HEAD").strip()}"'), 2)

    def test_the_page_is_one_file_with_every_chapter_in_it(self):
        with shop() as book:
            book.ok("build")
            page = (book.path / BOOK / "index.html").read_text()
            self.assertEqual(re.findall(r'<article class="chapter" id="([a-z]+)"', page), ["shop", "orders"])
            self.assertNotRegex(page, r'<(script|link)[^>]+(src|href)=')
            self.assertNotIn(str(book.path), page)

    def test_a_diagram_loads_nothing_from_elsewhere_and_lavish_can_join_the_page(self):
        """Intent: the page needs no network, though Mermaid fetches what a diagram's text names.

        The reader's agent stays connected through Lavish, whose script comes from its own address into
        a frame where Safari 26 and older match no http address with 'self'.
        """
        with shop() as book:
            book.ok("build")
            page = (book.path / BOOK / "index.html").read_text()
            rules = re.findall(r'<meta http-equiv="Content-Security-Policy" content="([^"]*)">', page[: page.index("<style>")])
            self.assertEqual(len(rules), 1)
            allowed = {kind: set(sources) for kind, *sources in (rule.split() for rule in rules[0].split(";") if rule.strip())}
            self.assertEqual(set(allowed), {"img-src", "media-src", "font-src", "style-src"}, "no rule for scripts, and none that they fall back to")
            self.assertLessEqual(set().union(*allowed.values()), {"'none'", "'unsafe-inline'", "data:", "blob:"})
            # A chapter opened alone gets its rule from the page's script.
            alone = re.findall(r'httpEquiv: "Content-Security-Policy", content: "([^"]*)"', (book.path / BOOK / "book.js").read_text())
            self.assertEqual(alone, rules)

    def test_a_second_build_changes_nothing(self):
        with shop() as book:
            book.ok("build")
            before = {p.name: p.read_bytes() for p in (book.path / BOOK).rglob("*") if p.is_file()}
            book.ok("build")
            after = {p.name: p.read_bytes() for p in (book.path / BOOK).rglob("*") if p.is_file()}
            self.assertEqual(before, after)

    def test_the_book_stays_out_of_git_unless_the_owner_wants_it_in(self):
        with shop() as book:
            book.ok("build")
            self.assertEqual(book.git("status", "--porcelain"), "")
        with Book({"README.md": README}) as book:
            book.ok("start", "--commit", "The shop book")
            self.assertEqual(book.git("status", "--porcelain"), f"?? {BOOK}/\n")

    def test_the_template_is_accepted_as_it_is(self):
        """Intent: what stands around a chapter is checked, so the skill's own page must pass."""
        with shop() as book:
            text = (SKILL / "assets" / "chapter.html").read_text()
            for name, value in (("OTHER/PATH:LINE", "README.md:1"), ("PATH:FIRST-LAST", "README.md:3-4"), ("CHAPTER-ID-PASSAGE", "more-one"), ("CHAPTER-ID", "more")):
                text = text.replace(name, value)
            book.chapters(**{"03_more": text})
            # The page of changes lies one folder higher, so it names the same files without ../
            changes = re.sub(r"<section.*</section>\n", "", text, flags=re.S).replace("../", "").replace('id="more"', 'id="changes"')
            (book.path / BOOK / "changes.html").write_text(changes)
            self.assertIn("6 passages, 0 out of date", book.ok("build"))

    def test_a_backslash_or_a_quote_in_a_word_reaches_the_page(self):
        """Intent: the book is honest about names, and awks differ in how they read a backslash.

        Old mawk and gawk --posix halve it in a replacement text; newer ones do not, so this can only
        fail on such an awk.
        """
        meaning = r'The folder C:\users\new, or "home" \"'
        with shop() as book:
            settings = book.path / BOOK / "book.txt"
            settings.write_text(settings.read_text().replace("The shop book", meaning))
            head = book.git("rev-parse", "HEAD").strip()
            word = passage(
                "names-till", "README.md:3", '<p class="why" data-kind="stated">So.</p>',
                more=f' data-word="till" data-short="{html.escape(meaning)}" data-since="{head}"',
            )
            book.chapters(**{"03_names": chapter("names", word)})
            book.ok("build")
            text = (book.path / BOOK / "book-data.js").read_text()
            string = r'"(?:[^"\\]|\\.)*"'
            title = re.search(rf"^title: ({string}), repo: ", text, re.M)
            entry = re.search(rf'^"till": \[({string}), "names-till"\],$', text, re.M)
            self.assertEqual([json.loads(found.group(1)) for found in (title, entry)], [meaning, meaning])

    def test_edits_that_are_not_committed_are_named_and_the_book_is_not_one(self):
        """Intent: line numbers are read at the last commit, so the writer must know which files differ."""
        with Book({"README.md": README, "shop/orders.py": ORDERS}) as book:
            book.ok("start", "--commit", "The shop book")
            book.chapters(shop=chapter("shop", passage("shop-what", "README.md:3")))
            self.assertNotIn("not committed", book.ok("build"))
            book.git("add", "-A")
            book.git("commit", "-qm", "docs: add the book")
            (book.path / "notes.txt").write_text("Buy flour\n")
            page = book.path / BOOK / "index.html"
            page.write_text(page.read_text() + "\n")
            for command in ("build", "status", "open"):
                self.assertNotIn("not committed", book.ok(command))
                self.assertIn("edited: 0,", (book.path / BOOK / "book-data.js").read_text())
            (book.path / "README.md").write_text("One line more\n" + README)
            for command in ("build", "status", "open"):
                self.assertRegex(book.ok(command), r"not committed: 1\..*\n  README\.md\n")
            self.assertIn("edited: 1,", (book.path / BOOK / "book-data.js").read_text())
        with Book({"README.md": README}) as book:
            (book.path / "README.md").write_text("One line more\n" + README)
            self.assertRegex(book.ok("start", "The shop book"), r"not committed: 1\..*\n  README\.md\n")

    def test_a_link_to_a_passage_that_is_not_there_is_named(self):
        with shop() as book:
            book.chapters(**{"03_more": chapter("more", passage("more-a", "README.md:3", '<p><a href="#gone">Then</a> <a href="#shop-what">So</a></p>'))})
            done = book.run("build")
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("03-more.html:9: links to #gone, which is not in the book", done.stderr)
            self.assertNotIn("shop-what", done.stderr)

    def test_it_runs_from_a_folder_inside_the_project(self):
        with shop() as book:
            done = subprocess.run(
                ["sh", str(SKILL / "scripts" / "book.sh"), "build"],
                cwd=book.path / "shop", env={**ENV, "ONBOARD_CACHE": str(book.cache)}, capture_output=True, text=True,
            )
            self.assertEqual((done.returncode, done.stderr), (0, ""))


# What is wrong with the chapter, the chapter, and the words of the refusal.
MISTAKES = {
    "a passage without an id": (passage("", "README.md:3"), "needs an id"),
    "an id used twice": (passage("a", "README.md:3") + passage("a", "README.md:4"), "the id a is used twice"),
    "no mark for stated or inferred": (passage("a", "README.md:3", kind="sure"), 'needs data-kind="stated" or "inferred"'),
    "no source": (passage("a", ""), "names no source"),
    "a source without lines": (passage("a", "README.md"), "has a source that cannot be read: README.md"),
    "lines that run backwards": (passage("a", "README.md:4-3"), "has a source that cannot be read: README.md:4-3"),
    "no commit": (passage("a", "README.md:3", commit=""), 'needs data-commit="new"'),
    "a file that is not there": (passage("a", "NOTES.md:1"), "NOTES.md is not a file at commit"),
    "lines past the end": (passage("a", "README.md:3-5"), "README.md:3-5 cannot be read as lines of text"),
    "a commit that is not there": (passage("a", "commit:0123456789"), "commit 0123456789 is not in this repository"),
    "a quote that differs": (
        passage("a", "README.md:3", '<pre data-quote="README.md:3">A web shop for two bakeries.</pre>'),
        "passage a shows other text than README.md:3-3",
    ),
    "a quote with a line too many": (
        passage("a", "README.md:3", '<pre data-quote="README.md:3">A web shop for one bakery.\nAnd more.</pre>'),
        "passage a shows other text than README.md:3-3",
    ),
    "a quote its passage does not name": (
        passage("a", "README.md:3", quote("README.md:3-4")),
        "quotes README.md:3-4, which its data-src does not cover",
    ),
    "code from nowhere": (passage("a", "README.md:3", "<pre>take(order)</pre>"), "code needs data-quote"),
    "a tag inside a quote": (
        passage("a", "README.md:3", '<pre data-quote="README.md:3">A web shop\n<b>for</b> one</pre>'),
        "write < as &lt; inside code",
    ),
    "a tag at the start of a quote": (
        passage("a", "README.md:3", '<pre data-quote="README.md:3"><b>A</b> web shop</pre>'),
        "write < as &lt; inside code",
    ),
    "a tag inside a diagram": (
        passage("a", "README.md:3", '<pre class="diagram">\nflowchart LR\nA["<b>x</b>"]\n</pre>'),
        "write < as &lt; inside a diagram",
    ),
    "two code blocks on one line": (
        passage("a", "README.md:3-4", quote("README.md:3") + quote("README.md:4")),
        "give each <pre> its own line",
    ),
    "words outside a passage": ("<p>Trust me.</p>\n", "this is outside a passage"),
    "a passage that is not closed": (passage("a", "README.md:3").replace("</section>\n", ""), "passage a is not closed"),
    "a passage inside a passage": (
        passage("a", "README.md:3", passage("b", "README.md:4")),
        "passage a is not closed before the next one",
    ),
    "a passage that starts in a line": ("<p>Hi</p>" + passage("a", "README.md:3"), "start a line with <section"),
    "words after a passage": (passage("a", "README.md:3").rstrip() + "<p>Hi</p>\n", "end the line after </section>"),
    "a word nobody explains": (
        passage("a", "README.md:3", '<p>The <dfn data-word="till">till</dfn>.</p>'),
        '<dfn data-word="till"> is not explained',
    ),
    "a word without its meaning": (
        passage("a", "README.md:3", '<p class="why" data-kind="stated">So.</p>', more=' data-word="till" data-since="HEAD"'),
        "the word till needs data-short",
    ),
    "a word without its commit": (
        passage("a", "README.md:3", '<p class="why" data-kind="stated">So.</p>', more=' data-word="till" data-short="Box"'),
        "the word till needs data-since",
    ),
    "a word without its reason": (
        passage("a", "README.md:3", more=' data-word="till" data-short="Box" data-since="HEAD"'),
        'needs <p class="why"',
    ),
    "an id on a line of text": (passage("a", "README.md:3", '<p id="book">Hi</p>'), "only a passage and a chapter have an id"),
    "a script": (passage("a", "README.md:3", "<script>alert(1)</script>"), "no script"),
    "a script on an element": (passage("a", "README.md:3", '<p onclick="x()">Hi</p>'), "no script"),
    "a picture from elsewhere": (passage("a", "README.md:3", '<picture src="https://x.example/a.png">'), "no script"),
    "a script after a quote": (
        passage(
            "a", "README.md:3-4",
            '<pre data-quote="README.md:3-4">A web shop for one bakery.\n'
            "Orders are kept in one file, because one person bakes.</pre><script>x()</script>",
        ),
        "no script",
    ),
    "a script after a diagram": (
        passage("a", "README.md:3", '<pre class="diagram">\nflowchart LR\n</pre><script>x()</script>'),
        "no script",
    ),
    "code after a diagram on its line": (
        passage("a", "README.md:3", '<pre class="diagram">\nflowchart LR\n</pre>' + quote("README.md:3")),
        "give each <pre> its own line",
    ),
    "a tag inside a diagram of one line": (
        passage("a", "README.md:3", '<pre class="diagram">flowchart LR; A[<b>x</b>]</pre>'),
        "write < as &lt; inside a diagram",
    ),
    "a script on a chapter line": (
        passage("a", "README.md:3") + "<!-- chapter --><script>x()</script>\n",
        "a <!-- chapter --> line holds nothing else",
    ),
    "a second start": (passage("a", "README.md:3") + "<!-- chapter -->\n", "a file has one <!-- chapter --> line"),
    "a picture as a background": (
        passage("a", "README.md:3", '<table background="https://x.example/a.png"></table>'),
        "no script",
    ),
    "a link with a space in it": (
        passage("a", "README.md:3", '<p><a href ="javascript:x()">Hi</a></p>'),
        "write each whole tag on one line",
    ),
    "a comment": (passage("a", "README.md:3", "<!--><script>x()</script>-->"), "write each whole tag on one line"),
    "a tag over two lines": (passage("a", "README.md:3", '<p\nonclick="x()">Hi</p>'), "write each whole tag on one line"),
    "a link that runs a script": (
        passage("a", "README.md:3", '<p><a href="java&#115;cript:x()">Hi</a></p>'),
        "a link goes to https://",
    ),
}


class Refusing(unittest.TestCase):
    def refused(self, book, words, *args, code=1):
        done = book.run(*args)
        self.assertIn(words, done.stderr)
        self.assertEqual(done.returncode, code, done.stderr)

    def test_a_chapter_with_a_mistake(self):
        with shop() as book:
            head = book.git("rev-parse", "HEAD").strip()
            for name, (body, words) in MISTAKES.items():
                with self.subTest(name):
                    book.chapters(**{"03_more": chapter("more", passage("fine", "README.md:1"), body.replace('"HEAD"', f'"{head}"'))})
                    self.refused(book, words, "build")
                    self.assertFalse((book.path / BOOK / "index.html").exists())

    def test_a_chapter_that_is_not_whole(self):
        whole = chapter("more", passage("a", "README.md:3"))
        for name, text, words in (
            ("no end", whole.replace("<!-- /chapter -->", ""), "needs its <!-- chapter -->"),
            ("no start", whole.replace("<!-- chapter -->", ""), "needs its <!-- chapter -->"),
            ("no passage", chapter("more"), "the chapter has no passage"),
            ("no article", re.sub(r"</?article.*?>", "", whole), "a chapter has one <article>"),
            ("no title", whole.replace(' data-title="A title"', ""), "a data-title"),
            ("a script around it", whole.replace("<body>", "<body><script>x()</script>"), "around a chapter"),
            ("a script from elsewhere", whole.replace("<body>", '<body><script src="https://x.example/a.js"></script>'), "around a chapter"),
            ("a picture around it", whole.replace("<body>", '<body><img src="../a.png">'), "around a chapter"),
            ("an id in use", whole.replace('id="more"', 'id="shop"'), "the id shop is used twice"),
        ):
            with self.subTest(name), shop() as book:
                book.chapters(**{"03_more": text})
                self.refused(book, words, "build")

    def test_a_page_of_changes_that_runs_a_script_or_shows_unchecked_code(self):
        for body, words in (
            ("<script>x()</script>", "no script"),
            ("<pre>take(order)</pre>", "shows no code"),
            (passage("a", "README.md:3"), "has no passages"),
        ):
            with self.subTest(body), shop() as book:
                (book.path / BOOK / "changes.html").write_text(
                    f'<!-- chapter -->\n<article class="chapter" id="changes" data-title="New">\n{body}\n</article>\n<!-- /chapter -->\n'
                )
                self.refused(book, words, "build")

    def test_a_page_of_changes_that_is_not_whole(self):
        with shop() as book:
            (book.path / BOOK / "changes.html").write_text("<p>New things</p>\n")
            self.refused(book, "the page needs its <!-- chapter -->", "build")

    def test_a_place_without_code_or_book(self):
        with tempfile.TemporaryDirectory() as folder:
            done = subprocess.run(
                ["sh", str(SKILL / "scripts" / "book.sh"), "status"], cwd=folder, env=ENV, capture_output=True, text=True
            )
            self.assertEqual((done.returncode, done.stderr), (2, "book: this is not a Git repository\n"))
        with Book(None) as book:
            self.refused(book, "has no commit yet", "status", code=2)
        with Book({"README.md": README}) as book:
            self.refused(book, "there is no book yet", "status", code=2)
            self.refused(book, "give the book a title", "start", code=2)
            book.ok("start", "The shop book")
            self.refused(book, "holds no chapter yet", "build", code=2)
            self.refused(book, "already holds a book", "start", "Another", code=2)

    def test_a_chapter_that_was_never_built(self):
        with shop() as book:
            for command in ("update", "open"):
                self.refused(book, "passages that were never built", command, code=2)

    def test_a_diff_from_a_commit_that_is_gone(self):
        with shop() as book:
            book.ok("build")
            settings = book.path / BOOK / "book.txt"
            settings.write_text(re.sub(r"(?m)^current=.*$", "current=" + "0" * 39 + "1", settings.read_text()))
            self.refused(book, "the commit this book was current at is not here", "diff", code=2)

    def test_a_git_that_fails_halfway(self):
        with shop() as book:
            book.ok("build")
            book.commit({"README.md": README.replace("one bakery", "two bakeries")})
            tools = book.cache / "tools"
            tools.mkdir()
            git = tools / "git"
            real = shlex.quote(shutil.which("git"))
            # Both questions about hashes read a list: of commit:path, then of commit^{commit}.
            for command, asked, words in (
                ("status", '"cat-file --batch-check"*) read -r first; case $first in *:*) exit 128 ;; esac', "could not read the sources"),
                (
                    "status",
                    '"cat-file --batch-check"*) read -r first; case $first in *:*) { echo "$first"; cat; } | REAL "$@"; exit ;; esac; exit 128',
                    "could not read the commits",
                ),
                ("status", '*" grep "*) exit 128', "could not count lines"),
                ("status", '*" diff -U0 "*) exit 128', "could not compare"),
                ("build", '"show "*) exit 128', "could not read shop/orders.py"),
            ):
                with self.subTest(words):
                    git.write_text(f'#!/bin/sh\ncase "$*" in {asked.replace("REAL", real)} ;; esac\nexec {real} "$@"\n')
                    git.chmod(0o755)
                    done = book.run(command, path=tools)
                    self.assertIn(words, done.stderr)
                    self.assertEqual((done.returncode, done.stdout), (2, ""))

    def test_done_without_an_update(self):
        with shop() as book:
            book.ok("build")
            self.refused(book, "no update was begun", "done", code=2)

    def test_done_while_a_passage_is_out_of_date(self):
        with shop() as book:
            book.ok("build")
            book.commit({"README.md": README.replace("one bakery", "two bakeries")})
            book.ok("update")
            self.refused(book, "1 passages are still out of date", "done")

    def test_a_download_of_mermaid_that_is_not_the_pinned_one(self):
        with shop() as book:
            (book.path / BOOK / "mermaid.min.js").unlink()
            (book.cache / "mermaid-11.17.2.min.js").unlink()
            tools = book.cache / "tools"
            tools.mkdir()
            curl = tools / "curl"
            curl.write_text('#!/bin/sh\nwhile [ "$1" != -o ]; do shift; done\necho "bad()" >"$2"\n')
            curl.chmod(0o755)
            env = {**ENV, "ONBOARD_CACHE": str(book.cache), "PATH": f"{tools}:{ENV['PATH']}"}
            done = subprocess.run(["sh", str(SKILL / "scripts" / "book.sh"), "build"], cwd=book.path, env=env, capture_output=True, text=True)
            self.assertIn("Mermaid could not be fetched, so diagrams show as text", done.stderr)
            self.assertNotIn("bad()", (book.path / BOOK / "index.html").read_text())


class Updating(unittest.TestCase):
    def test_an_update_from_start_to_end(self):
        with shop() as book:
            book.ok("build")
            untouched = book.chapter("02-orders.html").read_bytes()
            book.commit({"README.md": README.replace("one bakery", "two bakeries")})
            said = book.ok("update")
            self.assertIn("passages: 1 of 4 out of date", said)
            self.assertIn("next: rewrite the passages below", said)
            self.assertIn("out of date  01-shop.html\n    shop-what: README.md:3-3 changed", said)
            self.assertIn("current      02-orders.html", said)
            text = book.chapter("01-shop.html").read_text()
            book.chapter("01-shop.html").write_text(re.sub(r'(id="shop-what".*data-commit=)"\w+"', r'\1"new"', text))
            self.assertIn("rewritten  01-shop.html\nuntouched  02-orders.html\n", book.ok("done"))
            self.assertEqual(book.chapter("02-orders.html").read_bytes(), untouched)
            self.assertIn("next: nothing to rewrite", book.ok("status"))

    def test_an_update_that_was_not_finished_is_named(self):
        """Intent: a passage mended before the update is finished would be refused and lost, so the agent must know."""
        with shop() as book:
            book.ok("build")
            begun = "an update was begun and not finished"
            self.assertNotIn(begun, book.ok("update"))
            for command in ("status", "open", "build"):
                self.assertNotIn(begun, book.ok(command), "an update with nothing to rewrite has nothing to finish")
            book.commit({"README.md": README.replace("one bakery", "two bakeries")})
            self.assertNotIn(begun, book.ok("update"))
            text = book.chapter("01-shop.html").read_text()
            book.chapter("01-shop.html").write_text(re.sub(r'(id="shop-what"[^>]*data-commit=")[0-9a-f]+', r"\1new", text))
            for command in ("build", "status", "open"):
                said = book.ok(command)
                self.assertIn("0 out of date" if command == "build" else "nothing to rewrite", said)
                self.assertIn(begun, said)
            book.ok("done")
            self.assertNotIn(begun, book.ok("status"))

    def test_a_second_update_still_sees_an_early_edit(self):
        with shop() as book:
            book.ok("build")
            book.commit({"README.md": README.replace("one bakery", "two bakeries")})
            book.ok("update")
            text = book.chapter("02-orders.html").read_text()
            book.chapter("02-orders.html").write_text(text.replace("<h1>A title", "<h1>Another title"))
            book.ok("update")
            first = book.chapter("01-shop.html").read_text()
            book.chapter("01-shop.html").write_text(re.sub(r'(id="shop-what".*data-commit=)"\w+"', r'\1"new"', first))
            done = book.run("done")
            self.assertEqual(done.returncode, 1)
            self.assertIn("02-orders.html had no passage out of date", done.stderr)

    def test_a_passage_mended_after_an_update_that_found_nothing_stays_mended(self):
        """Intent: a question that shows a chapter was unclear improves it, and later updates keep that."""
        with shop() as book:
            book.ok("build")
            self.assertIn("next: nothing to rewrite", book.ok("update"))
            path = book.chapter("02-orders.html")
            path.write_text(path.read_text().replace("<h1>A title", "<h1>A clearer title"))
            book.ok("build")
            mended = path.read_bytes()
            book.commit({"README.md": README.replace("one bakery", "two bakeries")})
            book.ok("update")
            first = book.chapter("01-shop.html")
            first.write_text(re.sub(r'(id="shop-what".*data-commit=)"\w+"', r'\1"new"', first.read_text()))
            self.assertIn("untouched  02-orders.html", book.ok("done"))
            self.assertEqual(path.read_bytes(), mended)

    def test_a_book_checked_out_with_crlf_can_be_updated(self):
        """Intent: it works on Windows, where Git may turn every line end of a committed book into CRLF."""
        with shop() as book:
            book.ok("build")
            for path in [*(book.path / BOOK / "chapters").iterdir(), book.path / BOOK / "book.txt"]:
                path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
            untouched = book.chapter("01-shop.html").read_bytes()
            book.commit({"shop/orders.py": ORDERS.replace("order.paid, amount", "order.paid, amount, 100")})
            book.ok("update")
            self.assertIn("+    return min(order.paid, amount, 100)", book.ok("diff"))
            path = book.chapter("02-orders.html")
            text = re.sub(rb'(id="orders-refund".*data-commit=)"\w+"', rb'\1"new"', path.read_bytes())
            path.write_bytes(re.sub(rb'(<pre data-quote="shop/orders.py:7-8">)[^<]*', rb"\1", text))
            self.assertIn("untouched  01-shop.html\nrewritten  02-orders.html\n", book.ok("done"))
            self.assertEqual(book.chapter("01-shop.html").read_bytes(), untouched)
            text = path.read_bytes()
            self.assertIn(b"def refund(order, amount):\r\n    return min(order.paid, amount, 100)</pre>\r\n", text)
            self.assertEqual(text.count(b"\n"), text.count(b"\r\n"))

    def test_a_word_that_is_gone_keeps_a_passage_for_the_chapters_that_use_it(self):
        """Intent: untouched chapters stay as they are, so a removed subject must not make an update impossible."""
        with shop() as book:
            head = book.git("rev-parse", "HEAD").strip()
            word = passage(
                "names-refund", "shop/orders.py:7-8", '<p class="why" data-kind="stated">So.</p>',
                more=f' data-word="refund" data-short="Money back" data-since="{head}"',
            )
            use = '<p>A <dfn data-word="refund">refund</dfn>, <a href="#names-refund">explained</a>.</p>'
            book.chapters(
                **{"02_orders": chapter("orders", passage("orders-use", "README.md:4", use)), "03_names": chapter("names", word)}
            )
            book.ok("build")
            untouched = book.chapter("02-orders.html").read_bytes()
            book.commit({"shop/orders.py": ORDERS.split("\n\n\n")[0] + "\n"})
            gone = book.git("rev-parse", "HEAD").strip()
            book.ok("update")
            names = book.chapter("03-names.html")
            text = re.sub(r'data-src="[^"]+" data-commit="\w+"', f'data-src="commit:{gone}" data-commit="new"', names.read_text())
            names.write_text(text)
            done = book.run("done")
            self.assertEqual((done.returncode, done.stderr), (0, ""))
            self.assertIn("untouched  02-orders.html\nrewritten  03-names.html\n", done.stdout)
            self.assertEqual(book.chapter("02-orders.html").read_bytes(), untouched)

    def test_the_page_of_changes_is_written_anew_only_once_it_was_seen(self):
        with shop() as book:
            book.ok("build")
            self.assertIn("changes page: write it", book.ok("update"))
            (book.path / BOOK / "changes.html").write_text(
                '<!-- chapter -->\n<article class="chapter" id="changes" data-title="New">\n<p>More</p>\n</article>\n<!-- /chapter -->\n'
            )
            self.assertIn("so add to it", book.ok("update"))
            book.ok("open")
            self.assertIn("so write it anew", book.ok("update"))
            page = book.path / BOOK / "changes.html"
            page.write_text(page.read_text().replace("More", "Even more"))
            self.assertIn("so add to it", book.ok("update"))

    def test_the_diff_covers_the_files_the_book_used(self):
        with shop() as book:
            book.ok("build")
            book.commit({"README.md": README.replace("one bakery", "two bakeries"), "notes.txt": "Buy flour\n"})
            said = book.ok("diff")
            self.assertIn("+A web shop for two bakeries.", said)
            self.assertIn("notes.txt", said)
            self.assertNotIn("+Buy flour", said)

    def test_a_persons_own_git_settings_change_nothing(self):
        with shop() as book:
            book.ok("build")
            edited = ORDERS.replace("def take", "# Orders\ndef take").replace("paid, amount", "paid, 0")
            book.commit({"shop/orders.py": edited})
            said = book.ok("status")
            self.assertIn("orders-refund: shop/orders.py:7-8 changed", said)
            self.assertNotIn("orders-take", said)
            for name, value in (
                ("diff.noprefix", "true"), ("diff.mnemonicPrefix", "true"), ("diff.context", "9"), ("diff.interHunkContext", "9"),
                ("diff.renames", "copies"), ("diff.external", "false"), ("color.ui", "always"),
                ("diff.relative", "true"), ("grep.patternType", "fixed"),
            ):
                book.git("config", name, value)
            self.assertEqual(book.ok("status"), said)


def side_by_side(check, cases):
    """Most of a case is waiting for Git, so four run at once. The first that fails is raised."""
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        return list(pool.map(check, cases))


class Rules(unittest.TestCase):
    """The five rules of the book, checked on the real script."""

    def test_a_current_passage_still_reads_the_same(self):
        """Rules 1 and 5, for every change between two files of up to 4 lines of 2 kinds."""
        olds = [text for n in range(1, 5) for text in itertools.product("ab", repeat=n)]
        news = [None, *(text for n in range(5) for text in itertools.product("ab", repeat=n))]
        cases = {f"f/{i}-{j}.txt": (old, new) for i, old in enumerate(olds) for j, new in enumerate(news)}
        lines = lambda text: "".join(f"{line}\n" for line in text)
        with Book({path: lines(old) for path, (old, _) in cases.items()}) as book:
            book.ok("start", "Every small change")
            sources = [
                (path, first, last)
                for path, (old, _) in cases.items()
                for first in range(1, len(old) + 1)
                for last in range(first, len(old) + 1)
            ]
            book.chapters(all=chapter("all", *(passage(f"p{n}", f"{p}:{a}-{b}") for n, (p, a, b) in enumerate(sources))))
            book.ok("build")
            book.commit({path: None if new is None else lines(new) for path, (_, new) in cases.items()})
            book.ok("open")
            today = book.today()
            wrong, current = [], 0
            for path, first, last in sources:
                old, new = cases[path]
                where = today.get((path, f"{first}-{last}"))
                if where:
                    current += 1
                    a, b = map(int, where.split("-"))
                    if new is None or old[first - 1:last] != new[a - 1:b]:
                        wrong.append((old, new, first, last, where))
                elif old == new:
                    wrong.append((old, new, first, last, "called out of date"))
            self.assertEqual(wrong[:3], [])
            # Calling everything out of date would be safe and useless.
            self.assertGreater(current, len(sources) // 4)

    def test_what_cannot_be_read_is_out_of_date(self):
        """Rule 5: each way a source can stop being readable."""
        for name, change, why in (
            ("gone", {"README.md": None}, "README.md is gone"),
            ("no longer text", {"README.md": "\0\1\2"}, "README.md"),
            ("hidden from diff", {".gitattributes": "README.md -diff\n", "README.md": README + "More\n"}, "README.md"),
        ):
            with self.subTest(name), shop() as book:
                book.ok("build")
                book.commit(change)
                said = book.ok("status")
                self.assertIn("passages: 2 of 4 out of date", said)
                self.assertIn(f"shop-what: {why}", said)
        with self.subTest("the commit is gone"), shop() as book:
            book.ok("build")
            head = book.git("rev-parse", "HEAD").strip()
            path = book.chapter("01-shop.html")
            path.write_text(path.read_text().replace(head, "0" * 39 + "1"))
            self.assertIn("passages: 2 of 4 out of date", book.ok("status"))

    def test_the_whole_book_is_rebuilt_above_half(self):
        """Rule 3, for every number of passages up to 6 and every number out of date."""

        def check(total):
            with Book({f"{n}.txt": "one\n" for n in range(total)}) as book:
                book.ok("start", "Counting")
                book.chapters(all=chapter("all", *(passage(f"p{n}", f"{n}.txt:1") for n in range(total))))
                book.ok("build")
                for out in range(total + 1):
                    if out:
                        book.commit({f"{out - 1}.txt": "two\n"})
                    said = book.ok("status")
                    self.assertIn(f"passages: {out} of {total} out of date", said)
                    expected = "nothing" if out == 0 else "rebuild" if out / total > 0.5 else "rewrite"
                    self.assertRegex(said, rf"(?m)^next: {expected} ")

        side_by_side(check, range(1, 7))

    def changed_project(self, chance):
        """A project of 4 files, a chapter on each, and one commit that changes some of them."""
        texts = {f"src/{name}.txt": [chance.choice(["", f"{name} {n} <&> {chance.random():.3f}\\n"]) for n in range(12)] for name in "abcd"}
        book = Book({path: "\n".join(lines) + "\n" for path, lines in texts.items()})
        book.ok("start", "Generated")
        ranges = {}
        for number, path in enumerate(texts, 1):
            parts = []
            for n in range(3):
                first = chance.randint(1, 12)
                last = chance.randint(first, 12)
                ranges[f"c{number}-p{n}"] = (path, first, last)
                parts.append(passage(f"c{number}-p{n}", f"{path}:{first}-{last}", quote(f"{path}:{first}-{last}")))
            book.chapters(**{f"0{number}": chapter(f"c{number}", *parts)})
        book.ok("build")
        return book, texts, ranges

    def test_an_update_leaves_the_other_chapters_alone(self):
        """Rule 2, on 25 generated changes. The seeds are fixed, so each run tries the same ones."""

        def check(case):
            chance = random.Random(f"update {case}")
            book, texts, ranges = self.changed_project(chance)
            with book:
                path = chance.choice(sorted(texts))
                lines = list(texts[path])
                at = chance.randrange(12)
                lines[at] = "another line"
                book.commit({path: "\n".join(lines) + "\n"})
                # Worked out from the change and the lines each passage names, not from what the script says.
                affected = {
                    f"0{id[1]}.html" for id, (file, first, last) in ranges.items() if file == path and first <= at + 1 <= last
                }
                self.assertEqual(set(re.findall(r"out of date  (\S+)", book.ok("update"))), affected)
                names = {p.name for p in (book.path / BOOK / "chapters").iterdir()}
                before = {name: book.chapter(name).read_bytes() for name in names}
                for name in affected:
                    text = re.sub(r'data-commit="\w+"', 'data-commit="new"', book.chapter(name).read_text())
                    book.chapter(name).write_text(re.sub(r"(<pre [^>]*>)[^<]*", r"\1", text))
                other = chance.choice(sorted(names - affected))
                book.chapter(other).write_bytes(before[other].replace(b"</h1>", b", edited</h1>"))
                stray = book.run("done")
                self.assertEqual(stray.returncode, 1, stray.stdout)
                self.assertIn(f"{other} had no passage out of date", stray.stderr)
                book.chapter(other).write_bytes(before[other])
                report = book.ok("done")
                for name in names - affected:
                    self.assertEqual(book.chapter(name).read_bytes(), before[name])
                    self.assertIn(f"untouched  {name}", report)
                return bool(affected)

        # Some changes hit a passage and some hit none, or half of the rule went untried.
        self.assertEqual(set(side_by_side(check, range(25))), {True, False})

    def test_every_quote_is_in_the_code(self):
        """Rule 4, on 25 generated books, each with one quote changed by a letter, a line or a space."""

        def check(case):
            chance = random.Random(f"quote {case}")
            book, texts, ranges = self.changed_project(chance)
            with book:
                page = (book.path / BOOK / "index.html").read_text()
                shown = re.findall(r'<pre data-quote="([^":]+):(\d+)-(\d+)">([^<]*)</pre>', page)
                self.assertEqual([(p, int(a), int(b)) for p, a, b, _ in shown], list(ranges.values()))
                for path, first, last, text in shown:
                    # A browser drops one line end right after <pre>.
                    self.assertEqual(html.unescape(text.removeprefix("\n")).split("\n"), texts[path][int(first) - 1:int(last)])
                file = book.chapter(f"0{chance.randint(1, 4)}.html")
                whole = file.read_text()
                hit = chance.choice(list(re.finditer(r"<pre [^>]*>([^<]+)</pre>", whole)))
                text = hit.group(1)
                at = chance.randrange(len(text))
                changed = chance.choice(["\n" + text[:at] + "~" + text[at + 1:], text + "\nmore", text + " ", "\n\n" + text])
                file.write_text(whole[:hit.start(1)] + changed + whole[hit.end(1):])
                done = book.run("build")
                self.assertEqual(done.returncode, 1, repr(changed))
                self.assertIn("shows other text than", done.stderr)

        side_by_side(check, range(25))


if __name__ == "__main__":
    unittest.main()
