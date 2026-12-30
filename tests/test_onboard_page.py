"""The page of onboard in a real browser: the days it shows.

Intent: the reader sees when a book was made and when each chapter was written, and a book from before these days
were kept says that it has none. Needs Chrome or Chromium, named by CHROME when it is not in a usual place.
"""

import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

from test_onboard import BOOK, chapter, passage, shop

PLACES = ("google-chrome", "chromium", "chromium-browser", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


def browser():
    found = next(filter(None, map(shutil.which, [os.environ.get("CHROME", ""), *PLACES])), None)
    if not found:
        raise AssertionError("no Chrome or Chromium here: install one, or name it in CHROME")
    return found


def shown(page):
    """The page as Chrome holds it once its scripts ran."""
    profile = tempfile.mkdtemp(prefix="onboard-page-")
    # West of Greenwich, where a day read as midnight UTC shows as the day before.
    process = subprocess.Popen(
        # Without the mock, Chrome on a Mac may ask for the keychain, which the scratch home of scripts/mac-check.sh lacks.
        [browser(), "--headless", "--disable-gpu", "--no-first-run", "--use-mock-keychain", f"--user-data-dir={profile}", "--dump-dom", page.as_uri()],
        env={**os.environ, "TZ": "America/Los_Angeles"}, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        encoding="utf-8",
    )
    try:
        lines = []
        # Chrome on a Mac may stay open after it wrote the page, so the page's last line is the end, not Chrome's exit.
        for line in process.stdout:
            lines.append(line)
            if line.rstrip().endswith("</html>"):
                break
        return "".join(lines)
    finally:
        process.kill()
        process.wait()
        process.stdout.close()
        shutil.rmtree(profile, ignore_errors=True)


def dated(id, day):
    return chapter(id, passage(f"{id}-one", "README.md:3")).replace(' data-title=', f' data-written="{day}" data-title=')


def days(text):
    """What stands under each chapter's title, and the first sentence under the contents."""
    main = text[text.index('<main id="book">'):]
    top = re.search(r"</ol><p>(.*?)\.? Checked against", main).group(1)
    return top, re.findall(r'</h1><p class="when">(.*?)</p>', main)


class TheDays(unittest.TestCase):
    def test_the_newest_chapter_dates_the_book(self):
        with shop() as book:
            book.chapters(**{"01_shop": dated("shop", "2026-12-29"), "02_orders": dated("orders", "2026-11-03")})
            book.ok("build")
            top, chapters = days(shown(book.path / BOOK / "index.html"))
            self.assertEqual(top, "Last generated Dec 29, 2026")
            self.assertEqual(chapters, ["Written Dec 29, 2026", "Written Nov 3, 2026"])

    def test_a_book_without_days_says_so(self):
        with shop() as book:
            book.ok("build")
            top, chapters = days(shown(book.path / BOOK / "index.html"))
            self.assertEqual(top, "No date: this book is from before books kept one")
            self.assertEqual(chapters, ["No date", "No date"])

    def test_a_chapter_with_no_real_day_has_none(self):
        """The template's own words, left in by mistake, and a month that is not there."""
        with shop() as book:
            book.chapters(**{"01_shop": dated("shop", "YYYY-MM-DD"), "02_orders": dated("orders", "2026-13-01")})
            book.ok("build")
            top, chapters = days(shown(book.path / BOOK / "index.html"))
            self.assertEqual(top, "No date: this book is from before books kept one")
            self.assertEqual(chapters, ["No date", "No date"])


if __name__ == "__main__":
    unittest.main()
