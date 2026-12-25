"""A made-up project in a throwaway Git repository, for the checks to judge."""

import os
import pathlib
import shutil
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "new-project"
SCRIPTS = SKILL / "scripts"

# The person's own Git settings, such as signing or hooks, stay out of the made-up projects.
ENV = {
    **{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "Owner",
    "GIT_AUTHOR_EMAIL": "owner@example.com",
    "GIT_COMMITTER_NAME": "Owner",
    "GIT_COMMITTER_EMAIL": "owner@example.com",
}

RULES = """
## 10.1 Rules to prove

| Rule | In plain words | Tool |
|---|---|---|
| R1 | A customer never gets back more than they paid. | Lean |
| R2 | An order ships only after it is paid. | TLA+ |
"""

PIECES = """
## Pieces

| Done | # | Piece | Needs | Rules | Check | Done when |
|---|---|---|---|---|---|---|
| [ ] | 1 | Take an order | - | none | e2e: one order | the check passes |
| [ ] | 2 | Refund an order | 1 | R1 | unit tests | the check passes |
| [ ] | 3 | Ship an order | 1 | R2 | unit tests | the check passes |
"""

APPROVED = "Status: approved 2026-12-25\n"
DRAFT = "Status: draft\n"


def documents(status=APPROVED):
    return {
        "VISION.md": f"# Vision\n\n{status}Size: medium\n\nA web shop for one bakery.\n",
        "docs/PRD.md": f"# Shop - product requirements\n\n{status}\nOrders, refunds and shipping.\n",
        "docs/ARCHITECTURE.md": f"# Shop - design\n\n{status}{RULES}",
        "docs/BUILD-PLAN.md": f"# Shop - build plan\n\n{status}{PIECES}",
    }


CHECK = {
    "scripts/plan-first.sh": (SCRIPTS / "plan-first.sh").read_text(),
    "scripts/proofs.sh": (SCRIPTS / "proofs.sh").read_text(),
    ".github/workflows/plan-first.yml": (SKILL / "assets" / "plan-first.yml").read_text(),
}


class Project:
    def __init__(self, files=None):
        self.path = pathlib.Path(tempfile.mkdtemp(prefix="new-project-"))
        self.git("init", "-q", "-b", "main")
        if files is not None:
            self.commit(files)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        shutil.rmtree(self.path, ignore_errors=True)

    def git(self, *args):
        return subprocess.run(
            ["git", *args], cwd=self.path, env=ENV, check=True, capture_output=True, text=True
        ).stdout

    def write(self, files):
        for name, text in files.items():
            file = self.path / name
            if text is None:
                file.unlink()
                continue
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(text.encode())

    def commit(self, files):
        self.write(files)
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "change")

    def branch(self, files, name="change"):
        self.git("switch", "-q", "-c", name)
        self.commit(files)

    def edit(self, name, old, new):
        text = (self.path / name).read_text()
        assert old in text, f"{old!r} is not in {name}"
        return {name: text.replace(old, new)}

    def run(self, script, *args, env=None):
        done = subprocess.run(
            ["sh", str(SCRIPTS / script), *args],
            cwd=self.path,
            env={**ENV, **(env or {})},
            capture_output=True,
            text=True,
        )
        return done.returncode, done.stdout + done.stderr
