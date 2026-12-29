"""The made-up project the other tests use.

Intent: a test leaves nothing behind on the computer it runs on. On Windows, each made-up project once left its folder
in the temporary folder, and no test looked there.
"""

import stat
import unittest

from project import Project


class Throwaway(unittest.TestCase):
    def test_the_whole_folder_is_gone_afterwards(self):
        with Project({"README.md": "Shop\n"}) as project:
            kept = [file for file in (project.path / ".git" / "objects").rglob("*") if file.is_file()]
            self.assertTrue([file for file in kept if not file.stat().st_mode & stat.S_IWRITE], "Git made no read-only file")
        self.assertFalse(project.path.exists())


if __name__ == "__main__":
    unittest.main()
