"""What people install from here: the skills, its templates, the workflow and the runbook."""

import itertools
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

from project import CHECK, ENV, ROOT, SKILL, Project, a_write_is_refused, documents, refusing_own_temporary_folder, run_workflow

RUNBOOK = ROOT / "infinitary" / "new-project"
PLAN = "docs/BUILD-PLAN.md"
SPECS = SKILL / "assets" / "proofs" / "tla"
CONFIG = "proofs/tla/R2.cfg"
# Has the config check another rule, in as many bytes as before.
SWAP = f"sed 's/^INVARIANT R2/INVARIANT R1/' {CONFIG} > config\nmv config {CONFIG}\n"
SWAPPING_FILTER = "filter.swap.smudge \"sed 's/^INVARIANT R2/INVARIANT R1/'\"\n"
# Ways for a script to change the config so that `git reset --hard` leaves or makes the edit.
HIDDEN_EDITS = {
    "skip-worktree": f"git update-index --skip-worktree {CONFIG}\n{SWAP}",
    "the old file times": (
        "git config core.trustctime false\ngit config core.checkStat minimal\n"
        f"touch -t 200001010000 {CONFIG} stamp\ngit update-index --refresh\n{SWAP}touch -r stamp {CONFIG}\n"
    ),
    "a file monitor that saw nothing": (
        "printf '#!/bin/sh\\nprintf \"seen\\\\000\"\\n' > .git/monitor\nchmod +x .git/monitor\n"
        f"git config core.fsmonitor .git/monitor\ngit update-index --fsmonitor\ngit status\n{SWAP}"
    ),
    "a commit in place of the judged one": (
        f"judged=$(git rev-parse HEAD)\n{SWAP}git commit -qam later\n"
        'later=$(git rev-parse HEAD)\ngit reset -q --hard "$judged"\ngit replace "$judged" "$later"\n'
    ),
    "another text in Git's own store": (
        "kept() { echo \".git/objects/$(echo \"$1\" | sed 's|^..|&/|')\"; }\n"
        f"old=$(kept \"$(git rev-parse HEAD:{CONFIG})\")\n{SWAP}"
        f'new=$(kept "$(git hash-object -w {CONFIG})")\nrm -f "$old"\ncp "$new" "$old"\n'
    ),
    "a hook": (
        f"mkdir -p .git/hooks\ncat > .git/hooks/post-index-change <<'HOOK'\n#!/bin/sh\n{SWAP}HOOK\n"
        "chmod +x .git/hooks/post-index-change\n"
    ),
    "a filter of the repository": (
        f"mkdir -p .git/info\necho '{CONFIG} filter=swap' > .git/info/attributes\n"
        f"git config {SWAPPING_FILTER}rm {CONFIG}\n"
    ),
    "a filter of the person": (
        f"echo '{CONFIG} filter=swap' > \"$RUNNER_TEMP/attributes\"\n"
        'git config --global core.attributesFile "$RUNNER_TEMP/attributes"\n'
        f"git config --global {SWAPPING_FILTER}rm {CONFIG}\n"
    ),
    "a hook of the person": (
        f"mkdir \"$RUNNER_TEMP/hooks\"\ncat > \"$RUNNER_TEMP/hooks/post-index-change\" <<'HOOK'\n#!/bin/sh\n{SWAP}HOOK\n"
        'chmod +x "$RUNNER_TEMP/hooks/post-index-change"\ngit config --global core.hooksPath "$RUNNER_TEMP/hooks"\n'
    ),
    "an encoding of the person": (
        "mkdir -p \"$XDG_CONFIG_HOME/git\"\n"
        "echo '*.cfg working-tree-encoding=UTF-16' > \"$XDG_CONFIG_HOME/git/attributes\"\nrm proofs/tla/*.cfg\n"
    ),
    "an encoding in a new file": (
        "echo '*.cfg working-tree-encoding=UTF-16' > proofs/tla/.gitattributes\nrm proofs/tla/*.cfg\n"
    ),
}
# What Git itself can change in a file it writes, by an attribute that a pull request commits. A filter needs a
# program from the settings, which no commit holds.
CONVERSIONS = ("working-tree-encoding=UTF-16", "working-tree-encoding=UTF-32", "ident", "text eol=crlf")
# Infinitary refuses a runbook with any other kind of file (its 0.8 release).
RUNBOOK_FILES = {
    ".md", ".txt", ".json", ".html", ".css", ".svg", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".bmp",
}
# With its text gone from Git's store, the config cannot be read as committed at all.
REFUSED = {"another text in Git's own store": "the committed files cannot be read back after proofs/setup.sh"}


def front_matter(file):
    head = file.read_text().split("---\n")[1]
    return dict(line.split(": ", 1) for line in head.splitlines() if ": " in line)


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


class TheSkill(unittest.TestCase):
    def test_an_agent_can_load_it(self):
        """Intent: any agent that reads the Agent Skills format can load it (agentskills.io/specification)."""
        for file in (ROOT / "skills").glob("*/SKILL.md"):
            fields = front_matter(file)
            self.assertEqual(fields["name"], file.parent.name)
            self.assertLessEqual(len(fields["description"]), 1024)
            self.assertLess(len(file.read_text().splitlines()), 200)

    def test_every_file_it_names_is_in_the_folder(self):
        """Intent: a skill is installed as one folder, so a file it sends an agent to is in it."""
        for skill in (ROOT / "skills").iterdir():
            for file in [skill / "SKILL.md", *(skill / "references").glob("*.md")]:
                for name in re.findall(r"`((?:references|assets|scripts)/[^`<]*)`", file.read_text()):
                    self.assertTrue((skill / name).exists(), f"{skill.name}/{file.name} names {name}")

    def test_verify_code_keeps_the_notices_of_what_it_adapts(self):
        """Intent: the folder installed alone keeps the notices of Lauren Tan and Infinitary Labs, Inc."""
        notices = (ROOT / "skills" / "verify-code" / "LICENSE").read_text()
        for holder in ("Copyright (c) 2026 Lauren Tan", "Copyright (c) 2026 Infinitary Labs, Inc."):
            self.assertIn(holder, notices)
        self.assertIn("The above copyright notice and this permission notice shall be included", notices)

    def test_scripts_check_out_with_line_ends_sh_can_run(self):
        """Intent: verify-code and onboard run on Windows, where Git may turn a script's line ends into CRLF.

        The folder alone, as installed, keeps its own rule.
        """
        for name, main in (("verify-code", "scripts/check.sh"), ("onboard", "scripts/book.sh")):
            with self.subTest(name):
                skill = ROOT / "skills" / name
                files = {p.relative_to(skill).as_posix(): p.read_text() for p in skill.rglob("*") if p.is_file()}
                scripts = sorted(file for file in files if file.endswith(".sh"))
                self.assertIn(main, scripts)
                with Project(files) as project:
                    said = project.git("check-attr", "eol", "--", *scripts)
                self.assertEqual(said.splitlines(), [f"{file}: eol: lf" for file in scripts])

    def test_no_command_is_installed_as_a_skill(self):
        """Intent: /firstmate is a Claude Code command, so no other agent installs it as a skill."""
        self.assertEqual(sorted(p.parent.name for p in ROOT.rglob("SKILL.md")), ["new-project", "onboard", "repeat-tests", "sb", "verify-code"])


class TheCommand(unittest.TestCase):
    def test_it_answers_to_first_mate(self):
        """Intent: /firstmate also runs when the person says "first mate", and then asks for a yes before it sends.

        The yes is Claude following the command's text, which only a live chat can show.
        """
        fields = front_matter(ROOT / "commands" / "firstmate.md")
        self.assertNotIn("disable-model-invocation", fields)
        self.assertIn('"first mate"', fields["description"])


class TheTemplates(unittest.TestCase):
    """Intent: each planning document starts from its template, and the check can read it."""

    def filled(self, name):
        text = (SKILL / "assets" / name).read_text()
        text = re.sub(r"\[NEEDS CLARIFICATION[^\]]*\]", "Nothing open.", text)
        return text.replace("Status: draft", "Status: approved 2026-12-25").replace(
            "<small, medium or large>", "medium"
        )

    def test_filled_templates_pass_the_check(self):
        vision = self.filled("VISION.md").split("## Done when")[0]
        filled = {
            "VISION.md": vision,
            "docs/PRD.md": self.filled("PRD.md"),
            "docs/ARCHITECTURE.md": self.filled("ARCHITECTURE.md"),
            "docs/BUILD-PLAN.md": self.filled("BUILD-PLAN.md"),
        }
        small = {"VISION.md": self.filled("VISION.md").replace("Size: medium", "Size: small")}
        for files, next_piece in ((filled, "piece 1, <A thin slice from end to end"), (small, "(rules R1)")):
            with Project({"README.md": "Shop\n"}) as project:
                project.branch(files)
                code, said = project.run("plan-first.sh", "guard", "main")
                self.assertEqual(code, 0, said)
                project.git("switch", "-q", "main")
                project.git("merge", "-q", "change")
                self.assertIn(next_piece, project.run("plan-first.sh", "status")[1])


    def test_the_tables_of_the_joining_page_pass_the_check(self):
        """Intent: an agent that copies the page's tables into a small project's one document can join it."""
        page = (SKILL / "references" / "existing-code.md").read_text()
        rules, pieces = (re.search(rf"## {name}\n\n((?:\|.*\n)+)", page)[1] for name in ("Covers", "Pieces"))
        vision = (
            "# Shop\n\nStatus: approved 2026-12-27\nSize: small\nJoined: 2026-12-27\n\n"
            f"## Rules to prove\n\n{rules}\n## Pieces\n\n{pieces}"
        )
        code = {"src/refund.py": "1\n", "src/ship/van.py": "1\n", "src/orders/new.py": "1\n", "src/ui.py": "1\n"}
        with Project(code) as project:
            project.branch({"VISION.md": vision, **CHECK})
            judged, said = project.run("plan-first.sh", "guard", "main")
            self.assertEqual(judged, 0, said)
            project.git("switch", "-q", "main")
            project.git("merge", "-q", "change")
            said = project.run("plan-first.sh", "status")[1]
            self.assertIn("next is piece 2, Prove R1 (rules R1).", said)
            self.assertIn("  R2  src/ship/,src/orders/*.py\n", said)


def no_rules():
    files = documents()
    files["docs/ARCHITECTURE.md"] = "# Design\n\nStatus: approved\n\n## Rules to prove\n\nNone: one page of text.\n"
    files["docs/BUILD-PLAN.md"] = files["docs/BUILD-PLAN.md"].replace("| R1 |", "| none |").replace("| R2 |", "| none |")
    return files


class TheTemporaryFolder(unittest.TestCase):
    """Intent: an agent can run these scripts in Claude Code's sandbox. On a Mac it allows TMPDIR and refuses the
    person's own temporary folder, where each script ended with "mkdtemp failed"."""

    RULES = "| Rule | In plain words | Tool | Covers | Checked |\n|---|---|---|---|---|\n| R1 | It adds up. | Test | a | - |\n"
    # For each script: its arguments, a project it accepts, and what it then says.
    SCRIPTS = {
        "new-project/scripts/proofs.sh": ([], no_rules(), "ok: no rule to prove."),
        "verify-code/scripts/check.sh": (
            [], {"a": "1\n", "proofs/RULES.md": RULES, "proofs/cases/R1.sh": "true\n"},
            "ok: every rule asked for passed its check.",
        ),
        "onboard/scripts/book.sh": (["start", "Shop"], {"README.md": "Shop\n"}, "onboard-book"),
    }

    def run_with(self, tmpdir, script):
        """Runs a script on its project with this TMPDIR, None for unset, and says how it ended."""
        args, files, _ = self.SCRIPTS[script]
        env = {name: value for name, value in ENV.items() if name != "TMPDIR"}
        if tmpdir is not None:
            env["TMPDIR"] = tmpdir
        with Project(files) as project:
            allowed = [project.path, *([tmpdir] if tmpdir else [])]
            done = subprocess.run(
                [*refusing_own_temporary_folder(*allowed), "sh", str(ROOT / "skills" / script), *args],
                cwd=project.path, env=env, capture_output=True, text=True,
            )
        return done.returncode, done.stdout + done.stderr

    def test_a_script_runs_where_only_tmpdir_is_allowed(self):
        """With no TMPDIR a script uses /tmp. Claude Code's sandbox refuses that too, so there it must say so."""
        no_tmp = a_write_is_refused("/tmp")
        for script, (_, _, words) in self.SCRIPTS.items():
            with tempfile.TemporaryDirectory() as folder:
                spaced = pathlib.Path(folder, "a b")
                spaced.mkdir()
                for tmpdir in (folder, f"{folder}/", str(spaced), "", None):
                    with self.subTest(script=script, tmpdir=tmpdir):
                        code, said = self.run_with(tmpdir, script)
                        if no_tmp and not tmpdir:
                            self.assertEqual(code, 2, said)
                            self.assertIn("cannot make a temporary folder in /tmp", said)
                        else:
                            self.assertEqual(code, 0, said)
                            self.assertIn(words, said)
                        self.assertEqual([os.listdir(folder), os.listdir(spaced)], [["a b"], []], "it left a folder")

    def test_the_tests_start_no_sandbox_inside_one(self):
        """macOS refuses it, so in Claude Code's sandbox every test that started one failed."""
        inside = (
            "import subprocess, sys; from project import refusing_own_temporary_folder as refusing; "
            "sys.exit(subprocess.run([*refusing(), 'true']).returncode)"
        )
        with tempfile.TemporaryDirectory() as folder:
            done = subprocess.run(
                [*refusing_own_temporary_folder(folder), sys.executable, "-B", "-c", inside],
                cwd=ROOT / "tests", capture_output=True, text=True,
            )
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_a_tmpdir_that_is_not_there_stops_a_script(self):
        """Exit 2: the script could not judge, which is no refusal of the project."""
        for script in self.SCRIPTS:
            with self.subTest(script), tempfile.TemporaryDirectory() as folder:
                code, said = self.run_with(f"{folder}/gone", script)
                self.assertEqual(code, 2, said)
                self.assertIn(f"cannot make a temporary folder in {folder}/gone", said)


class TheTrialCopy(unittest.TestCase):
    """Intent: a fix an agent tries while a project joins never lands in the owner's project. In Claude Code's sandbox
    on a Mac a plain mktemp fails, and one agent's trial then ran there."""

    def run_the_page(self, tmpdir):
        """Runs the page's command, then a trial in the folder it printed. Says how the command ended, what it
        printed, and what the trial left in the owner's project."""
        page = (SKILL / "references" / "existing-code.md").read_text()
        command = re.search(r"```sh\n(.*mktemp.*)\n```", page)
        self.assertIsNotNone(command, "the page gives no command for the copy")
        with Project({"bill.py": "1\n"}) as project:
            sandbox = refusing_own_temporary_folder(project.path, tmpdir)
            done = subprocess.run(
                [*sandbox, "sh", "-c", command[1]],
                cwd=project.path, env={**ENV, "TMPDIR": tmpdir}, capture_output=True, text=True,
            )
            copy = done.stdout.strip()
            if copy:
                pathlib.Path(copy, "bill.py").write_text("2\n")
                subprocess.run(["git", "commit", "-qam", "fix: trial"], cwd=copy, env=ENV, check=True)
            left = project.git("log", "--all", "--format=%s"), project.git("status", "--short")
            self.assertEqual((project.path / "bill.py").read_text(), "1\n")
        return done, copy, left

    def test_the_command_makes_a_copy_apart_from_the_project(self):
        with tempfile.TemporaryDirectory() as folder:
            spaced = pathlib.Path(folder, "a b")
            spaced.mkdir()
            done, copy, left = self.run_the_page(str(spaced))
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(pathlib.Path(copy).parent, spaced)
        self.assertEqual(left, ("change\n", ""))

    def test_a_copy_that_cannot_be_made_fails_and_names_no_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            done, copy, _ = self.run_the_page(f"{folder}/gone")
        self.assertNotEqual(done.returncode, 0)
        self.assertEqual(copy, "")


class TheWorkflow(unittest.TestCase):
    """Intent: the check runs on every pull request, and one that edits a script is judged by the old copy."""

    def pull_request(self, base, change):
        with Project({**CHECK, **base}) as project:
            project.branch(change(project))
            return run_workflow(project)

    def test_a_finished_piece_passes(self):
        passed, said = self.pull_request(
            no_rules(),
            lambda p: {"src/app.ts": "\n", **p.edit("docs/BUILD-PLAN.md", "| [ ] | 1 |", "| [x] | 1 |")},
        )
        self.assertTrue(passed, said)

    def test_a_pull_request_that_empties_the_check_is_judged_by_the_old_one(self):
        passed, said = self.pull_request(
            no_rules(),
            lambda p: {"src/app.ts": "\n", "scripts/plan-first.sh": "exit 0\n", "scripts/proofs.sh": "exit 0\n"},
        )
        self.assertFalse(passed, said)
        self.assertIn("Change the check in a pull request of its own", said)

    def test_a_setup_script_does_not_change_what_judges_its_pull_request(self):
        """Intent: a pull request's proofs/setup.sh once wrote over the copied check, and a missing proof passed.

        Rule: whatever files of the check, the project or its Git history that script writes, the base
        branch's check judges the files as committed. Every mix of the four writes below, in a script
        the pull request adds and in one it edits. The pull request finishes a piece with no proof.
        """
        writes = (
            'echo "exit 0" > "$RUNNER_TEMP/check/proofs.sh"\n',
            'echo "exit 0" > "$RUNNER_TEMP/check/plan-first.sh"\n',
            f"sed 's/^| .x. | 2 |/| [ ] | 2 |/' {PLAN} > plan\nmv plan {PLAN}\n",
            'echo "exit 0" > scripts/proofs.sh\ngit commit -qam later\ngit update-ref refs/remotes/origin/main HEAD\n',
        )
        mixes = [mix for size in range(len(writes) + 1) for mix in itertools.combinations(writes, size)]
        for before in ({}, {"proofs/setup.sh": "echo installed\n"}):
            for mix in mixes:
                with self.subTest(before=before, mix=mix):
                    passed, said = self.pull_request(
                        {**documents(), **before},
                        lambda p: {
                            "src/app.ts": "\n",
                            "proofs/setup.sh": "set -e\n" + "".join(mix) + "echo the setup ran\n",
                            **p.edit("docs/BUILD-PLAN.md", "| [ ] | 2 |", "| [x] | 2 |"),
                        },
                    )
                    self.assertIn("the setup ran", said)
                    self.assertIn("proofs/Rules/R1.lean is missing, and piece 2 is marked done", said)
                    self.assertFalse(passed, said)
        self.assertEqual(len(mixes), 16)

    def test_a_setup_script_cannot_hide_its_edit_from_git(self):
        """Intent: a setup script once changed a committed file behind Git's back, and the check judged its text.

        Rule: the check reads the proofs as committed, however that script hid its edit from Git. The config
        as committed is refused for the broken setup that is missing beside it, the edited one for its rule.
        """
        for name, script in HIDDEN_EDITS.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as own:
                with Project({**CHECK, **documents()}) as project:
                    project.branch({
                        "src/app.ts": "\n",
                        "proofs/setup.sh": f"set -e\n{script}echo the setup ran\n",
                        **{f"proofs/tla/{file}": (SPECS / file).read_text() for file in ("Order.tla", "R2.cfg")},
                        **project.edit(PLAN, "| [ ] | 3 |", "| [x] | 3 |"),
                    })
                    # The person's settings are these, not those of whoever runs the tests.
                    passed, said = run_workflow(
                        project, {"GIT_CONFIG_GLOBAL": f"{own}/config", "XDG_CONFIG_HOME": own}
                    )
                self.assertIn("the setup ran", said)
                self.assertIn(REFUSED.get(name, "proofs/tla/R2.broken.cfg is missing"), said)
                self.assertFalse(passed, said)

    def test_a_committed_attribute_does_not_change_the_plan_the_check_reads(self):
        """Intent: a pull request once committed an encoding that garbled the plan on checkout, and its missing
        proof passed.

        Rule: the check reads the rules and pieces as committed, whatever text a committed attribute has Git
        write in their files. Every conversion of Git's own, set in either folder, with a setup script and
        without one. With "ident" the committed comment before the pieces ends on its line, and the one in
        the file ends after them.
        """
        for conversion, folder, setup in itertools.product(CONVERSIONS, ("", "docs/"), (False, True)):
            with self.subTest(conversion=conversion, folder=folder, setup=setup):
                with Project({**CHECK, **documents()}) as project:
                    plan = project.edit(PLAN, "| [ ] | 2 |", "| [x] | 2 |")[PLAN]
                    plan = plan.replace("| Done |", "<!-- $Id:-->$\n\n| Done |") + "\n-->\n"
                    script = {"proofs/setup.sh": "echo the setup ran\n"} if setup else {}
                    project.branch({"src/app.ts": "\n", PLAN: plan, **script})
                    # On its own, or "git add" would convert the documents too.
                    project.write({f"{folder}.gitattributes": f"*.md {conversion}\n"})
                    project.git("add", f"{folder}.gitattributes")
                    project.git("commit", "-q", "-m", "attributes")
                    # As a new checkout has them.
                    for file in documents():
                        (project.path / file).unlink()
                    project.git("checkout", "-q", "--", ".")
                    self.assertNotEqual((project.path / PLAN).read_bytes(), plan.encode())
                    passed, said = run_workflow(project)
                self.assertEqual("the setup ran" in said, setup, said)
                self.assertIn("proofs/Rules/R1.lean is missing, and piece 2 is marked done", said)
                self.assertFalse(passed, said)


class TheRunbook(unittest.TestCase):
    def test_infinitary_accepts_its_files(self):
        """Intent: Infinitary refuses a runbook that holds a program or names no author and version."""
        files = [p for p in RUNBOOK.rglob("*") if p.is_file()]
        self.assertTrue(files)
        for file in files:
            self.assertIn(file.suffix, RUNBOOK_FILES)
            self.assertFalse(file.is_symlink())
        manifest = json.loads((RUNBOOK / "runbook.json").read_text())
        self.assertTrue(manifest["author"] and manifest["version"])
        self.assertTrue((RUNBOOK / manifest["firstmate"]).is_file())

    def test_it_repeats_no_stage_rule(self):
        """Intent: one text holds the process, so the runbook copies no run of ten words from it."""
        guide = words((RUNBOOK / "guide.md").read_text())
        held = {tuple(guide[i : i + 10]) for i in range(len(guide) - 9)}
        for file in [SKILL / "SKILL.md", *(SKILL / "references").glob("*.md"), *(SKILL / "assets").glob("*.md")]:
            text = words(file.read_text())
            copied = [" ".join(text[i : i + 10]) for i in range(len(text) - 9) if tuple(text[i : i + 10]) in held]
            self.assertEqual(copied, [], file.name)


if __name__ == "__main__":
    unittest.main()
