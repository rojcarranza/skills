"""The check of the verify-code skill, run with the real Lean and TLA+ tools on a made-up shop.

Intent, in the owner's words: a skill to do formal verification with TLA+, Lean and a run of the
app, at work, on existing code, without planning documents and without Infinitary. A rule passes
only when its check succeeded: no check passes by default.
"""

import concurrent.futures
import itertools
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

from project import ENDS_THE_TABLE, ENV, ROOT, ROW_FORMS, SCRIPTS, Project, contents, written

SKILL = ROOT / "skills" / "verify-code"
CHECK = str(SKILL / "scripts" / "check.sh")
STARTER = SKILL / "assets" / "proofs"
TOOLS = os.environ.get("VERIFY_TOOLS") or str(pathlib.Path.home() / ".cache" / "verify-code")

RULES = """# Rules

| Rule | In plain words | Tool | Covers | Checked |
|---|---|---|---|---|
| R1 | A customer never gets back more than they paid. | Lean | bin/refund.sh | - |
| R2 | An order ships only after it is paid. | TLA+ | bin/ship.sh | - |
| R3 | The shop never pays back more than was paid. | Run | bin/*.sh | - |
| R4 | No refund asked for is larger than what is left, for every amount up to 6. | Test | bin/refund.sh | - |
"""
SHOP = """#!/bin/sh
while read -r paid refunded asked; do
  left=$((paid - refunded))
  if [ "$asked" -lt "$left" ]; then echo "$asked"; else echo "$left"; fi
done
"""
SHIP = '#!/bin/sh\n[ "$1" = paid ] && echo shipped\n'
USE = """#!/bin/sh
paid_back=$(echo "1000 0 1001" | sh bin/refund.sh)
echo "asked 1001 of 1000, got $paid_back" >"$VERIFY_EVIDENCE/refund.txt"
[ "$paid_back" -le 1000 ]
"""
BOUNDED = """#!/bin/sh
for paid in 0 1 2 3 4 5 6; do
  for asked in 0 1 2 3 4 5 6 7; do
    back=$(echo "$paid 0 $asked" | sh bin/refund.sh)
    [ "$back" -le "$paid" ] || { echo "paid $paid, asked $asked, got $back"; exit 1; }
  done
done
"""


def shop():
    """A project that already has code, with the skill's own examples as its proofs."""
    files = {
        f"proofs/{file.relative_to(STARTER).as_posix()}": file.read_text(encoding="utf-8")
        for file in STARTER.rglob("*")
        if file.is_file() and file.parent.name != "run"
    }
    files.update({
        "proofs/RULES.md": RULES,
        "proofs/cases/R1.sh": "exec sh bin/refund.sh\n",
        "proofs/cases/R2.sh": "sh bin/ship.sh paid && ! sh bin/ship.sh unpaid\n",
        "proofs/cases/R3.sh": USE,
        "proofs/cases/R4.sh": BOUNDED,
        "proofs/run/health.sh": 'test "$(echo "1 0 0" | sh bin/refund.sh)" = 0\n',
        "bin/refund.sh": SHOP,
        "bin/ship.sh": SHIP,
    })
    return files


class Checked(unittest.TestCase):
    def check(self, files, *args, env=None):
        with Project(files) as project:
            return project.run(CHECK, *args, env={"VERIFY_TOOLS": TOOLS, **(env or {})})


# A command-line shop that takes a refund up to what was paid, and one whose options were renamed.
APP = """#!/bin/sh
[ "$5" -le "$3" ] || { echo "refused: more than was paid"; exit 1; }
"""
RENAMED = """#!/bin/sh
echo "unknown option $2" >&2; exit 2
"""


class TheExamples(unittest.TestCase):
    """Intent: agents copy these scripts, and a check never passes by default."""

    def test_an_app_that_only_fails_is_not_a_refusal(self):
        for app, holds in ((APP, True), (RENAMED, False)):
            with Project({"bin/shop": app}) as project:
                (project.path / "bin" / "shop").chmod(0o755)
                done = subprocess.run(["sh", str(STARTER / "cases" / "R3.sh")], cwd=project.path,
                                      env={**ENV, "VERIFY_EVIDENCE": str(project.path)}, capture_output=True, text=True)
            self.assertEqual(done.returncode == 0, holds, done.stdout + done.stderr)

    def test_cleanup_fails_while_the_app_still_runs(self):
        for app, stops in (("exec sleep 60", True), ("trap '' TERM; exec sleep 60", False)):
            with Project({"proofs/evidence/.keep": ""}) as project:
                pid_file = project.path / "proofs" / "evidence" / "server.pid"
                subprocess.run(["sh", "-c", f'sh -c "{app}" >/dev/null 2>&1 & echo $! >proofs/evidence/server.pid; sleep 1'],
                               cwd=project.path, check=True)
                pid = int(pid_file.read_text())
                try:
                    done = subprocess.run(["sh", str(STARTER / "run" / "cleanup.sh")], cwd=project.path,
                                          capture_output=True, text=True, timeout=60)
                    self.assertEqual(done.returncode == 0, stops, done.stderr)
                    self.assertEqual(pid_file.exists(), not stops)
                finally:
                    if not stops:
                        # On Windows, $! is a process number of Git Bash, which os.kill does not know.
                        subprocess.run(["sh", "-c", f"kill -9 {pid}"], check=True)


class OneText(unittest.TestCase):
    def test_both_skills_check_a_proof_the_same_way(self):
        """Intent: the check comes from new-project's proofs.sh, and each skill folder stands alone."""
        theirs = (SCRIPTS / "proofs.sh").read_text(encoding="utf-8")
        ours = (SKILL / "scripts" / "check.sh").read_text(encoding="utf-8")
        for start, end in (("ELAN_VERSION=", "stop() {"), ("# Two checks may start", "rules=$(plan rules)")):
            part = theirs[theirs.index(start):theirs.index(end)].rstrip("\n")
            self.assertIn(part, ours)


PROOF = "  unfold refund\n  omega\n"
# name: exit code, words it says, (file, old, new) edits, files replaced or removed
SCENARIOS = {
    "every rule passes": (0, ["ok       R1   Lean  proved for every input", "12 cases agree",
                              "ok       R2   TLA+  no order of events breaks it", "ok       R3   Run ",
                              "one run proves nothing", "ok       R4   Test"], [], {}),
    # A bug planted in the project's code, for each method.
    "Lean: the shop pays back too much": (1, ['Lean says "600", the shipped program says "601"'],
                                          [("bin/refund.sh", '"$asked" -lt "$left"', '"$asked" -le "$paid"')], {}),
    "TLA+: the shop ships unpaid": (1, ["REFUSED  R2", "failed the replay"], [],
                                    {"bin/ship.sh": "#!/bin/sh\necho shipped\n"}),
    "Run: the shop pays what is asked": (1, ["REFUSED  R3", "the run of the app failed"],
                                         [("bin/refund.sh", 'echo "$left"', 'echo "$asked"')], {}),
    "Test: the shop pays what is asked": (1, ["REFUSED  R4", "got 1"],
                                          [("bin/refund.sh", 'echo "$left"', 'echo "$asked"')], {}),
    # A proof is missing, unfinished, or read by a weaker check.
    "no Lean proof": (1, ["R1.lean is missing, so there is no proof"], [], {"proofs/Rules/R1.lean": None}),
    "no spec": (1, ["R2.cfg is missing"], [], {"proofs/tla/R2.cfg": None, "proofs/tla/R2.broken.cfg": None}),
    "an unfinished proof": (1, ["the proof is unfinished (sorry)"], [("proofs/Rules/R1.lean", PROOF, "  sorry\n")], {}),
    "a Lean proof nobody ties to the program": (1, ["nothing ties the proof"], [], {"proofs/cases/R1.sh": None}),
    "a spec with no replay": (1, ["nothing replays the broken order"], [], {"proofs/cases/R2.sh": None}),
    "a broken setup that passes": (1, ["the broken setup did not break R2"],
                                   [("proofs/tla/R2.broken.cfg", "AskPayment = FALSE", "AskPayment = TRUE")], {}),
    "a Lean rule listed as a test": (1, ["R1.lean is there, and RULES.md gives R1 the tool Test"],
                                     [("proofs/RULES.md", "| Lean |", "| Test |")], {}),
    "a TLA+ rule listed as a run": (1, ["R2.cfg is there, and RULES.md gives R2 the tool Run"],
                                    [("proofs/RULES.md", "| TLA+ |", "| Run |")], {}),
    "a check of a rule that is not listed": (1, ["R9.sh checks R9, which proofs/RULES.md does not list"], [],
                                             {"proofs/cases/R9.sh": "exit 0\n"}),
    "a test with no script": (1, ["nothing checks the rule"], [], {"proofs/cases/R4.sh": None}),
    "a test that fails": (1, ["proofs/cases/R4.sh failed: no"], [], {"proofs/cases/R4.sh": "echo no; exit 1\n"}),
    # A run of the app that shows nothing.
    "a run with no script": (1, ["nothing drives the app"], [], {"proofs/cases/R3.sh": None}),
    "no health check": (1, ["nothing shows the app is worth driving"], [], {"proofs/run/health.sh": None}),
    "a health check that fails": (1, ["the health check failed, so the app was not driven: down"], [],
                                  {"proofs/run/health.sh": "echo down; exit 1\n"}),
    "a launch nothing stops": (1, ["nothing stops what launch.sh starts"], [], {"proofs/run/launch.sh": "exit 0\n"}),
    "a launch that fails": (1, ["proofs/run/launch.sh failed: no port"], [],
                            {"proofs/run/launch.sh": "echo no port; exit 1\n", "proofs/run/cleanup.sh": "exit 0\n"}),
    "a cleanup that fails": (1, ["proofs/run/cleanup.sh failed, so the app may still run"], [],
                             {"proofs/run/launch.sh": "exit 0\n", "proofs/run/cleanup.sh": "exit 1\n"}),
    "a run that leaves no evidence": (1, ["left no evidence in proofs/evidence/R3"], [], {"proofs/cases/R3.sh": "exit 0\n"}),
    # The list of rules cannot be read, so nothing passes.
    "no list": (2, ["proofs/RULES.md is missing"], [], {"proofs/RULES.md": None}),
    "a list with no rule": (2, ["lists no rule"], [], {"proofs/RULES.md": "# Rules\n"}),
    "another table": (2, ["the table starts with"], [("proofs/RULES.md", "| Rule |", "| Id |")], {}),
    "a row with a cell too few": (2, ["a row has five cells"], [("proofs/RULES.md", "| Test | bin/refund.sh |", "| Test |")], {}),
    "a rule with another name": (2, ['not "X4"'], [("proofs/RULES.md", "| R4 |", "| X4 |")], {}),
    "a rule listed twice": (2, ["R3 is listed twice"], [("proofs/RULES.md", "| R4 |", "| R3 |")], {}),
    "a rule without words": (2, ["R2 has no plain words"], [("proofs/RULES.md", "An order ships only after it is paid.", "")], {}),
    "an unknown tool": (2, ["needs the tool Lean, TLA+, Run or Test"], [("proofs/RULES.md", "| Test |", "| Hope |")], {}),
    "a rule that covers nothing": (2, ["R4 names no file"], [("proofs/RULES.md", "| Test | bin/refund.sh |", "| Test | |")], {}),
    "a commit that is not one": (2, ["Checked is a commit"], [("proofs/RULES.md", "bin/ship.sh | - |", "bin/ship.sh | main |")], {}),
}


class TheCheck(Checked):
    def test_scenarios(self):
        for name, (code, words, edits, replaced) in SCENARIOS.items():
            with self.subTest(name):
                files = shop()
                for file, old, new in edits:
                    self.assertIn(old, files[file])
                    files[file] = files[file].replace(old, new, 1)
                for file, text in replaced.items():
                    if text is None:
                        del files[file]
                    else:
                        files[file] = text
                got, said = self.check(files)
                self.assertEqual(got, code, said)
                for word in words:
                    self.assertIn(word, said)

    def test_folders_named_from_the_project(self):
        """Intent: a relative TMPDIR was lost where the check enters proofs/ or its own folder, and good proofs were
        refused. A relative VERIFY_TOOLS was lost the same way."""
        for name, folder in (("TMPDIR", "a b"), ("VERIFY_TOOLS", "tools")):
            with self.subTest(name), Project({**shop(), "a b/.keep": ""}) as project:
                (project.path / "tools").symlink_to(TOOLS)
                code, said = project.run(CHECK, "R1", "R2", env={"VERIFY_TOOLS": TOOLS, name: folder})
                self.assertEqual(code, 0, said)
                self.assertIn("ok       R1   Lean  proved for every input", said)
                self.assertIn("ok       R2   TLA+  no order of events breaks it", said)
                self.assertEqual(os.listdir(project.path / "a b"), [".keep"], "it left a folder")

    def test_outside_a_repository_nothing_passes(self):
        # No commit: Git's objects are read-only, which keeps rmtree from deleting them on Windows.
        with Project() as project:
            project.write(shop())
            shutil.rmtree(project.path / ".git")
            code, said = project.run(CHECK, env={"GIT_CEILING_DIRECTORIES": str(project.path.parent)})
        self.assertEqual(code, 2, said)
        self.assertIn("this is not a Git repository", said)

    def test_a_list_with_windows_line_ends(self):
        """Intent: it runs on Windows, where an editor may end lines with CRLF."""
        files = shop()
        files["proofs/RULES.md"] = RULES.replace("\n", "\r\n")
        code, said = self.check(files, "R4")
        self.assertEqual((code, "ok       R4" in said), (0, True), said)

    def test_a_rule_that_is_not_listed_is_no_pass(self):
        for asked in ("R7", "R[1-4]", "R."):
            code, said = self.check(shop(), asked)
            self.assertEqual(code, 2, said)
            self.assertIn(f"lists no rule {asked}", said)

    def test_no_pass_when_no_rule_was_checked(self):
        """Intent: a check never passes by default. Two names in one argument match no rule."""
        # Python quotes an argument for Windows only when it holds a space or a tab. Without the last space,
        # Git Bash there reads the two lines as two rules.
        code, said = self.check(shop(), "R4\nR9 ")
        self.assertEqual(code, 2, said)
        self.assertIn("no rule was checked", said)

    def test_it_commits_and_stages_nothing(self):
        """Intent, design point 8: the skill writes files and leaves every commit to the person."""
        with Project(shop()) as project:
            # Work in progress, which a check that staged or committed would pick up.
            project.write({"bin/new.sh": "exit 0\n"})
            before = project.git("rev-parse", "HEAD"), project.git("status", "--porcelain")
            code, said = project.run(CHECK, "R3", "R4", env={"VERIFY_TOOLS": TOOLS})
            self.assertEqual(code, 0, said)
            self.assertEqual((project.git("rev-parse", "HEAD"), project.git("status", "--porcelain")), before)


# Each part of a run of the app, in every state it can be in.
PART = {"ok": "exit 0\n", "fails": "exit 1\n", "none": None}
USES = {"ok": "echo saw >\"$VERIFY_EVIDENCE/seen.txt\"\n", "no evidence": "exit 0\n",
        "empty evidence": ": >\"$VERIFY_EVIDENCE/seen.txt\"\n",
        "fails": "echo saw >\"$VERIFY_EVIDENCE/seen.txt\"; exit 1\n", "none": None}


class EveryRunOfTheApp(Checked):
    def test_it_passes_only_when_every_part_holds(self):
        """Intent: a run rule passes only when launch, health check, use, evidence and cleanup held,
        and what was launched is cleaned up however the run ends. Every combination of the parts.
        """
        files = {"proofs/RULES.md": "| Rule | In plain words | Tool | Covers | Checked |\n|---|---|---|---|---|\n"
                 "| R1 | The app opens. | Run | app.sh | - |\n", "app.sh": "\n",
                 "proofs/.gitignore": "/evidence/\n"}
        with Project(files) as project:
            for launch, health, use, cleanup in itertools.product(PART, PART, USES, PART):
                parts = {"proofs/run/launch.sh": PART[launch], "proofs/run/health.sh": PART[health],
                         "proofs/cases/R1.sh": USES[use],
                         "proofs/run/cleanup.sh": None if cleanup == "none" else "echo >>cleaned\n" + PART[cleanup]}
                for name, text in parts.items():
                    (project.path / name).unlink(missing_ok=True)
                    if text is not None:
                        project.write({name: text})
                cleaned = project.path / "cleaned"
                cleaned.unlink(missing_ok=True)
                code, said = project.run(CHECK)
                unstoppable = launch != "none" and cleanup == "none"
                holds = (health == "ok" and use == "ok" and not unstoppable
                         and (launch == "none" or (launch, cleanup) == ("ok", "ok")))
                case = f"launch {launch}, health {health}, use {use}, cleanup {cleanup}: {said}"
                self.assertEqual(code, 0 if holds else 1, case)
                # Without a use script or a health check nothing starts.
                launches = launch != "none" and cleanup != "none" and use != "none" and health != "none"
                self.assertEqual(cleaned.exists(), launches, case)

    def test_evidence_of_an_earlier_run_is_not_counted(self):
        files = shop()
        files["proofs/cases/R3.sh"] = "exit 0\n"
        with Project(files) as project:
            project.write({"proofs/evidence/R3/old.txt": "seen last week\n"})
            code, said = project.run(CHECK, "R3")
        self.assertEqual(code, 1, said)
        self.assertIn("left no evidence", said)


class TheCleanUp(Checked):
    """Rule: whatever is a link on the way to the evidence, the check deletes, empties and changes nothing it leads to.

    Intent: a review of the same fault in new-project's proofs.sh found that a linked proofs/evidence had this check
    delete the folders of the same name outside the project.

    Bounded: every mix of LEADS for proofs, EVIDENCE for proofs/evidence, and HELD each as itself or as a link.
    """

    LEADS = ("a folder", "a link inside the project", "a link out of the project")
    EMPTY = ("a link to nothing", "missing")
    EVIDENCE = (*LEADS, "a link to a link out of the project", *EMPTY)
    # What an earlier run left: the folder of a run of the app, a log of its own, and the summary.
    HELD = ("R3", "R3.log", "summary.md")

    def judge(self, proofs, evidence, linked):
        with Project(shop()) as project, tempfile.TemporaryDirectory(dir=project.path.parent) as temp:
            outside, inside = pathlib.Path(temp), project.path / "src"
            inside.mkdir()

            def place(at, how, name):
                """Makes `at` a folder or a link to one, as `how` says, and gives the folder that holds its files."""
                folder = {"a folder": at, "a link inside the project": inside / name}.get(how, outside / name)
                folder.mkdir(parents=True, exist_ok=True)
                if how == "a link to a link out of the project":
                    (outside / "between").symlink_to(folder)
                    at.symlink_to(outside / "between")
                elif how != "a folder":
                    at.symlink_to(folder)
                return folder

            home = project.path / "proofs"
            if proofs != "a folder":
                moved = (inside if proofs == "a link inside the project" else outside) / "home"
                home.rename(moved)
                home.symlink_to(moved)
                home = moved
            if evidence == "a link to nothing":
                (home / "evidence").symlink_to(outside / "nothing")
            elif evidence != "missing":
                holds = place(home / "evidence", evidence, "kept")
                (holds / "notes.txt").write_text("notes of the owner")
                for name, link in zip(self.HELD, linked):
                    if name == "R3":
                        folder = place(holds / name, "a link out of the project" if link else "a folder", name)
                        (folder / "old.txt").write_text("seen last week")
                    elif link:
                        (outside / name).write_text(f"the text of {name}")
                        (holds / name).symlink_to(outside / name)
                    else:
                        (holds / name).write_text(f"the text of {name}")
            before = {folder: contents(folder) for folder in (project.path, outside)}
            # Set empty, since GitHub's own runs give a summary file and the check then leaves its own alone.
            code, said = project.run(CHECK, "R3", env={"GITHUB_STEP_SUMMARY": ""})
            after = {folder: contents(folder) for folder in (project.path, outside)}

        if proofs == "a link out of the project":
            self.assertEqual((code, after), (2, before), said)
            self.assertIn("proofs leads out of the project", said)
            return
        self.assertEqual(code, 0, said)
        self.assertEqual("proofs/evidence was a link" in said, "link" in evidence, said)
        own = (home / "evidence").relative_to(project.path)

        def split(files):
            """What is under the check's own evidence folder, and everything else."""
            ours = {name: text for name, text in files.items() if pathlib.Path(name).is_relative_to(own)}
            return ours, {name: text for name, text in files.items() if name not in ours}

        made, others = split(after[project.path])
        self.assertEqual((others, after[outside]), (split(before[project.path])[1], before[outside]), said)
        # A folder keeps what no run of the check wrote, and what a run wrote is new.
        kept = {"notes.txt"} if evidence == "a folder" else set()
        self.assertEqual(set(made), {str(own / name) for name in {"R3/refund.txt", "R3.log", "summary.md"} | kept}, said)
        self.assertEqual(made[str(own / "R3/refund.txt")], "asked 1001 of 1000, got 1000\n")
        self.assertIn("The shop never pays back more than was paid.", made[str(own / "summary.md")])

    def test_every_mix_of_links(self):
        mixes = [
            (proofs, evidence, linked)
            for proofs, evidence, *linked in itertools.product(self.LEADS, self.EVIDENCE, *[(False, True)] * len(self.HELD))
            if evidence not in self.EMPTY or not any(linked)
        ]
        self.assertEqual(len(mixes), 102)
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            runs = [(mix, pool.submit(self.judge, *mix)) for mix in mixes]
            for mix, run in runs:
                with self.subTest(mix):
                    run.result()


def touch(project):
    project.write({"src/a.py": "changed\n"})


# Each way a change can reach, or miss, the files a rule covers.
CHANGES = {
    "nothing": (False, lambda p: None),
    "a file no rule covers": (False, lambda p: p.commit({"other.py": "changed\n"})),
    "an edit": (True, touch),
    "a staged edit": (True, lambda p: (touch(p), p.git("add", "-A"))),
    "a committed edit": (True, lambda p: p.commit({"src/a.py": "changed\n"})),
    "a removed file": (True, lambda p: (p.path / "src" / "a.py").unlink()),
    "a removal that is committed": (True, lambda p: p.commit({"src/a.py": None})),
    "a renamed file": (True, lambda p: p.git("mv", "src/a.py", "moved.py")),
    "a new file a pattern covers": (True, lambda p: p.write({"src/c d.py": "new\n"})),
    "a new file a pattern covers, committed": (True, lambda p: p.commit({"src/c.py": "new\n"})),
}
COVERS = ["src/a.py", "src/*.py", "src", "lib.py, src/a.py"]


class EveryRowGitHubDraws(Checked):
    """Rule: each row that GitHub draws in the table of rules is read, or the check refuses the list.

    Intent: AGENTS.md, "A check that cannot read its input refuses". A rule in a row without its first "|" was left
    out, and the check said that every rule asked for passed.
    """

    # Here a comment or a code block hides no row between its |, so one that never closes hides none either.
    READ = {"between its |", "in a comment", "in a code block", "after a comment that never closes",
            "after text with a comment that never closes", "right under text with a comment that never closes",
            "in a code block that never closes",
            "in a comment that ends in a code block"}
    LEFT_OUT = {"in a comment of one line"}

    def test_every_two_rows_in_every_form(self):
        """Bounded: rules R1 and R2, each in every form, above a plain R3."""
        header = "# Rules\n\n| Rule | In plain words | Tool | Covers | Checked |\n|---|---|---|---|---|\n"
        mixes = list(itertools.product(ROW_FORMS, ROW_FORMS))
        with Project() as project:
            for first, second in mixes:
                forms = (("R1", first), ("R2", second), ("R3", "between its |"))
                project.write({"proofs/RULES.md": header + "".join(written(form, rule, "Holds. | Test | a.sh | -") for rule, form in forms)})
                left_out = self.LEFT_OUT | ({"no | at all"} if first in ENDS_THE_TABLE else set())
                with self.subTest(R1=first, R2=second):
                    # With no commit recorded, "changed" names every rule it read.
                    code, said = project.run(CHECK, "changed")
                    if first in self.READ | self.LEFT_OUT and second in self.READ | left_out:
                        listed = [f"{rule} was never checked: Holds." for rule, form in forms if form in self.READ]
                        self.assertEqual((code, said.splitlines()), (1, listed))
                    else:
                        self.assertEqual(code, 2, said)
        self.assertEqual(len(mixes), 289)

    def test_what_is_a_row(self):
        table = "| Rule | In plain words | Tool | Covers | Checked |\n|---|---|---|---|---|\n| R1 | Holds. | Test | a.sh | - |\n"
        for beside, line in {
            "R2 | Holds. | Test | a.sh | - |\n": 4,
            "<b>R2</b> | Holds. | Test | a.sh | - |\n": 4,
            "**R2** holds.\n": 4,
            "\n> | R2 | Holds. | Test | a.sh | - |\n": 5,
            "\n<!-- R2 | Holds. | Test | a.sh | - |\n": 5,
            "- R1 came first.\n": None,
            "1. R1 came first.\n": None,
            "> R1 came first.\n": None,
            "## More\nR1 came first.\n": None,
            "---\nR1 came first.\n": None,
            "```sh\nls | sort\n```\nR1 came first.\n": None,
            "</details>\n": None,
            "<!-- R2 | Holds. | Test | a.sh | - -->\n": None,
            "\nRun ls | sort first.\n": None,
        }.items():
            with self.subTest(beside=beside), Project({"proofs/RULES.md": table + beside}) as project:
                code, said = project.run(CHECK, "changed")
                if line:
                    self.assertEqual(code, 2, said)
                    self.assertIn(f"RULES.md line {line}: a row starts with |", said)
                else:
                    self.assertEqual((code, said), (1, "R1 was never checked: Holds.\n"))


class WhatChanged(Checked):
    """Intent: the skill starts when a change touches a listed rule, and upkeep reads what changed."""

    def listed(self, covers, commit):
        return ("| Rule | In plain words | Tool | Covers | Checked |\n|---|---|---|---|---|\n"
                f"| R1 | One. | Test | {covers} | {commit} |\n")

    def test_every_kind_of_change(self):
        for covers, (name, (touched, change)) in itertools.product(COVERS, CHANGES.items()):
            # One named file is not reached by a new file beside it.
            touched = touched and not ("pattern" in name and "*" not in covers and covers != "src")
            with self.subTest(covers=covers, change=name):
                with Project({"src/a.py": "one\n", "src/b.py": "two\n", "lib.py": "\n", "other.py": "\n"}) as project:
                    commit = project.git("rev-parse", "HEAD").strip()
                    project.write({"proofs/RULES.md": self.listed(covers, commit)})
                    change(project)
                    code, said = project.run(CHECK, "changed")
                    self.assertEqual(code, 1 if touched else 0, said)

    def test_it_cannot_judge(self):
        with Project({"a.py": "\n"}) as project:
            commit = project.git("rev-parse", "HEAD").strip()
            for listed, words in ((self.listed("a.py", "0123456789"), "does not have"),
                                  (self.listed("nowhere.py", commit), "matches no file")):
                project.write({"proofs/RULES.md": listed})
                code, said = project.run(CHECK, "changed")
                self.assertEqual(code, 2, said)
                self.assertIn(words, said)

    def test_a_rule_it_cannot_judge_hides_no_other(self):
        """Intent: after a squash merge a recorded commit is gone, and every other rule is still judged."""
        with Project({"a.py": "one\n", "b.py": "one\n"}) as project:
            commit = project.git("rev-parse", "HEAD").strip()
            project.write({"proofs/RULES.md": self.listed("a.py", "0123456789")
                           + f"| R2 | Two. | Test | nowhere.py | {commit} |\n| R3 | Three. | Test | b.py | {commit} |\n",
                           "b.py": "two\n"})
            code, said = project.run(CHECK, "changed")
        self.assertEqual(code, 2, said)
        for words in ("R1 was checked at 0123456789", "nowhere.py", "R3 changed since"):
            self.assertIn(words, said)
        self.assertNotIn("no covered file changed", said)

    def test_a_rule_never_checked_is_named(self):
        with Project({"a.py": "\n", "proofs/RULES.md": self.listed("a.py", "-")}) as project:
            code, said = project.run(CHECK, "changed")
        self.assertEqual(code, 1, said)
        self.assertIn("R1 was never checked", said)


if __name__ == "__main__":
    unittest.main()
