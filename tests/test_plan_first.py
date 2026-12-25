"""The stage check, run on made-up projects.

Intent: the owner approves a stage by merging its document, and until the build plan is merged a
pull request with product code fails. The first eight cases are the ones the plan names.
"""

import concurrent.futures
import itertools
import unittest

from project import APPROVED, CHECK, DRAFT, Project, documents

CODE = {"package.json": "{}\n", "src/app.ts": "export {}\n"}
SMALL = (
    "# Vision\n\n" + APPROVED + "Size: small\n\n## Rules to prove\n\nNone: it only prints a date.\n\n"
    "## Pieces\n\n| Done | # | Piece | Rules |\n|---|---|---|---|\n| [ ] | 1 | Print it | none |\n"
)
TICK_1 = ("| [ ] | 1 |", "| [x] | 1 |")


class PlannedCases(unittest.TestCase):
    def judge(self, base, change, code, *words):
        with Project(base) as project:
            project.branch(change)
            got, said = project.run("plan-first.sh", "guard", "main")
        self.assertEqual(got, code, said)
        for word in words:
            self.assertIn(word, said)

    def test_1_planning_documents_with_nothing_approved(self):
        self.judge({"README.md": "Shop\n"}, documents(DRAFT), 0)

    def test_2_product_code_before_the_plan_is_approved(self):
        self.judge(documents(DRAFT), CODE, 1, "VISION.md is not approved", "package.json", "src/app.ts")

    def test_3_a_change_that_approves_its_own_plan_and_adds_code(self):
        self.judge(documents(DRAFT), {**documents(), **CODE}, 1, "src/app.ts")

    def test_4_the_same_approvals_without_the_code(self):
        self.judge(documents(DRAFT), documents(), 0)

    def test_5_product_code_once_all_four_are_approved(self):
        plan = {"docs/BUILD-PLAN.md": documents()["docs/BUILD-PLAN.md"].replace(*TICK_1)}
        self.judge(documents(), {**CODE, **plan}, 0)

    def test_6_a_small_idea_with_its_one_document_approved(self):
        self.judge({"VISION.md": SMALL}, {"date.sh": "date\n", "VISION.md": SMALL.replace(*TICK_1)}, 0)

    def test_7_the_first_change_that_adds_the_check(self):
        self.judge({"README.md": "Shop\n"}, CHECK, 0)

    def test_skills_installed_in_the_project_are_no_product_code(self):
        installed = {".agents/skills/new-project/scripts/proofs.sh": "\n", ".claude/skills/new-project": "\n", "skills-lock.json": "{}\n"}
        self.judge(documents(DRAFT), installed, 0)
        self.judge(documents(DRAFT), {".claude/hooks/run.sh": "\n"}, 1, ".claude/hooks/run.sh")

    def test_8_a_change_that_weakens_the_check_before_approval(self):
        weak = {"scripts/plan-first.sh": "exit 0\n"}
        self.judge({**CHECK, **documents(DRAFT)}, weak, 1, "scripts/plan-first.sh")


class EveryMixOfApprovals(unittest.TestCase):
    """Rule: product code passes only when every planning document is approved on the base branch.

    Every mix of missing, draft and approved for the four documents, for a small and a larger
    idea, on the real script. A small idea has one planning document, its vision.
    """

    def judge(self, mix):
        states, small = mix
        base = {"README.md": "Shop\n"}
        for (name, text), state in zip(documents().items(), states):
            if name == "VISION.md" and small:
                text = SMALL
            if state != "missing":
                base[name] = text if state == "approved" else text.replace(APPROVED, DRAFT)
        plan = "VISION.md" if small else "docs/BUILD-PLAN.md"
        change = {"src/app.ts": "export {}\n"}
        if plan in base:
            change[plan] = base[plan].replace(*TICK_1)
        with Project(base) as project:
            project.branch(change)
            code, said = project.run("plan-first.sh", "guard", "main")
        needed = states[:1] if small and states[0] != "missing" else states
        return mix, code, 0 if set(needed) == {"approved"} else 1, said

    def test_every_mix(self):
        mixes = list(itertools.product(itertools.product(("missing", "draft", "approved"), repeat=4), (True, False)))
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            for mix, code, expected, said in pool.map(self.judge, mixes):
                with self.subTest(mix=mix):
                    self.assertEqual(code, expected, said)
        self.assertEqual(len(mixes), 162)


class WhatCountsAsApproved(unittest.TestCase):
    """Intent: the merge of a document that says approved is the approval, and nothing else is."""

    def first_line(self, status_line):
        with Project({"VISION.md": f"# Vision\n\n{status_line}\nA shop.\n"}) as project:
            return project.run("plan-first.sh", "status")[1].splitlines()[0]

    def test_the_status_line(self):
        for line, approved in {
            "Status: approved 2026-12-25": True,
            "Status: approved": True,
            "**Status:** approved 2026-12-25": True,
            "Status: approved 2026-12-25\r": True,
            "Status: draft": False,
            "Status: not approved": False,
            "Status: approved once the owner has read it": False,
            "Status: to be approved 2026-12-25": False,
        }.items():
            with self.subTest(line=line):
                said = self.first_line(line).split(None, 3)[3]
                self.assertEqual(said, "approved" if approved else "draft")

    def test_a_document_that_says_approved_waits_for_its_merge(self):
        with Project({"README.md": "Shop\n"}) as project:
            project.branch({"VISION.md": documents()["VISION.md"]})
            _, said = project.run("plan-first.sh", "status")
            self.assertIn("Stage 1 Idea: waiting for the owner to merge VISION.md", said)
            project.git("switch", "-q", "main")
            project.git("merge", "-q", "change")
            _, said = project.run("plan-first.sh", "status")
            self.assertIn("Stage 2 PRD: drafting docs/PRD.md", said)

    def test_the_build_and_the_release_stage(self):
        with Project(documents()) as project:
            self.assertIn("Stage 5 Build: next is piece 1, Take an order.", project.run("plan-first.sh", "status")[1])
            project.commit(project.edit("docs/BUILD-PLAN.md", "[ ]", "[x]"))
            self.assertIn("Stage 6 Release", project.run("plan-first.sh", "status")[1])

    def test_a_folder_with_no_commit_yet_is_at_stage_1(self):
        with Project() as project:
            code, said = project.run("plan-first.sh", "status")
            self.assertEqual(code, 0, said)
            self.assertIn("Stage 1 Idea: drafting VISION.md", said)


class ReadyForApproval(unittest.TestCase):
    """Intent: the owner approves each rule with the design, and each piece names the rules it touches."""

    def approve(self, name, old, new):
        ready = documents()
        self.assertIn(old, ready[name])
        with Project(documents(DRAFT)) as project:
            project.branch({**ready, name: ready[name].replace(old, new)})
            return project.run("plan-first.sh", "guard", "main")

    def test_what_a_document_needs(self):
        table = documents()["docs/ARCHITECTURE.md"].split("prove\n\n")[1]
        for name, old, new, code, word in [
            ("docs/PRD.md", "Orders,", "[NEEDS CLARIFICATION: which country?] Orders,", 1, "[NEEDS CLARIFICATION]"),
            ("docs/PRD.md", APPROVED, DRAFT, 1, "the stage before it is not approved"),
            ("docs/ARCHITECTURE.md", "Rules to prove", "Notes", 1, 'needs a "Rules to prove" section'),
            ("docs/ARCHITECTURE.md", table, "None: <why>\n", 1, 'needs a "Rules to prove" section'),
            ("docs/ARCHITECTURE.md", table, f"<!--\n{table}-->\n", 1, 'needs a "Rules to prove" section'),
            ("docs/ARCHITECTURE.md", table, f"```markdown\n{table}```\n", 1, 'needs a "Rules to prove" section'),
            ("docs/ARCHITECTURE.md", "| R2 |", "| R3 |", 1, "names rule R2, which the design does not list"),
            ("docs/BUILD-PLAN.md", "| R2 |", "| none |", 1, "No piece names rule R2"),
            ("docs/ARCHITECTURE.md", "| R2 |", "| second |", 2, "a rule is named R1, R2"),
            ("docs/ARCHITECTURE.md", "| R2 |", "| R1 |", 2, "listed twice"),
            ("docs/ARCHITECTURE.md", "TLA+", "tests", 2, "needs one tool"),
            ("docs/ARCHITECTURE.md", "A customer never gets back more than they paid.", "Refunds", 2, "no plain words"),
            ("docs/BUILD-PLAN.md", "## Pieces", "## Notes", 1, 'needs a "Pieces" table'),
            ("docs/BUILD-PLAN.md", "| 3 | Ship", "| last | Ship", 2, "a piece has a number"),
            ("docs/BUILD-PLAN.md", "| 3 | Ship", "| 2 | Ship", 2, "piece 2 is listed twice"),
            ("docs/BUILD-PLAN.md", "| R2 |", "| the shipping rule |", 2, "names its rules as R1, R2"),
            ("docs/BUILD-PLAN.md", "| Rules |", "| Laws |", 2, 'no column named "rules"'),
            ("docs/BUILD-PLAN.md", "| [ ] | 3 |", "| yes | 3 |", 2, "needs [ ] or [x]"),
        ]:
            with self.subTest(name=name, new=new[:30]):
                got, said = self.approve(name, old, new)
                self.assertEqual(got, code, said)
                self.assertIn(word, said)

    def test_a_project_with_no_rule_says_why(self):
        plan = documents()["docs/BUILD-PLAN.md"].replace("| R1 |", "| none |").replace("| R2 |", "| none |")
        design = documents()["docs/ARCHITECTURE.md"].split("| Rule |")[0] + "None: it shows one page of text.\n"
        with Project(documents(DRAFT)) as project:
            project.branch({**documents(), "docs/ARCHITECTURE.md": design, "docs/BUILD-PLAN.md": plan})
            code, said = project.run("plan-first.sh", "guard", "main")
        self.assertEqual(code, 0, said)


class DuringTheBuild(unittest.TestCase):
    """Intent: only the owner drops or changes a rule, and no piece slips in without naming itself."""

    def change(self, *edits, code=None, start=documents):
        with Project({**CHECK, **start()}) as project:
            files = dict(code or {})
            for name, old, new in edits:
                text = files.get(name) or (project.path / name).read_text()
                self.assertIn(old, text)
                files[name] = text.replace(old, new)
            project.branch(files)
            return project.run("plan-first.sh", "guard", "main")

    def test_changes_with_product_code(self):
        plan, design = "docs/BUILD-PLAN.md", "docs/ARCHITECTURE.md"
        tick = (plan, *TICK_1)
        rule_2 = "| R2 | An order ships only after it is paid. | TLA+ |\n"
        piece_3 = "| [ ] | 3 | Ship an order | 1 | R2 | unit tests | the check passes |\n"
        for edits, code, word in [
            ([tick], 0, "ok"),
            ([], 1, "marks no piece done"),
            ([tick, (design, rule_2, ""), (plan, "| R2 |", "| none |")], 1, "Rule R2 is gone"),
            ([tick, (design, "only after it is paid", "after it is packed")], 1, "Rule R2 was changed"),
            ([tick, (design, "| TLA+ |", "| Lean |")], 1, "Rule R2 was changed"),
            ([tick, (plan, "| R1 |", "| R2 |"), (plan, "| 1 | R2 | unit", "| 1 | R1, R2 | unit")], 0, "ok"),
            ([(plan, "| [ ] | 2 | Refund an order | 1 | R1 |", "| [x] | 2 | Refund an order | 1 | none |"),
              (plan, "| 1 | R2 |", "| 1 | R1, R2 |")], 1, "Piece 2 no longer names rule R1"),
            ([tick, (plan, piece_3, ""), (plan, "| R1 |", "| R1, R2 |")], 1, "Piece 3 is gone"),
            ([tick, ("scripts/proofs.sh", "set -eu", "exit 0")], 1, "Change the check in a pull request of its own"),
        ]:
            with self.subTest(word=word, edits=edits):
                got, said = self.change(*edits, code={"src/app.ts": "export {}\n"})
                self.assertEqual(got, code, said)
                self.assertIn(word, said)

    def test_a_finished_piece_stays_finished(self):
        done = lambda: {k: v.replace("| [ ] | 2 |", "| [x] | 2 |") for k, v in documents().items()}
        plan = "docs/BUILD-PLAN.md"
        code, said = self.change((plan, "| [x] | 2 |", "| [ ] | 2 |"), (plan, *TICK_1), code={"a.ts": "\n"}, start=done)
        self.assertEqual(code, 1, said)
        self.assertIn("Piece 2 was done and is now open", said)

    def test_the_owner_drops_a_rule_with_documents_alone(self):
        rule_2 = "| R2 | An order ships only after it is paid. | TLA+ |\n"
        code, said = self.change(
            ("docs/ARCHITECTURE.md", rule_2, ""), ("docs/BUILD-PLAN.md", "| R2 |", "| none |")
        )
        self.assertEqual(code, 0, said)

    def test_the_check_changes_in_a_pull_request_of_its_own(self):
        code, said = self.change(("scripts/proofs.sh", "set -eu", "set -eu # newer"))
        self.assertEqual(code, 0, said)

    def test_moving_a_file_into_the_documents_counts_as_removing_it(self):
        for moved in ("scripts/plan-first.sh", "src/app.ts"):
            text = CHECK["scripts/plan-first.sh"]
            with self.subTest(moved=moved), Project({**documents(DRAFT), moved: text}) as project:
                project.branch({moved: None, "docs/old.txt": text})
                code, said = project.run("plan-first.sh", "guard", "main")
                self.assertEqual(code, 1, said)
                self.assertIn(moved, said)

    def test_a_branch_from_before_the_approval_is_not_judged(self):
        with Project(documents(DRAFT)) as project:
            project.branch({"src/app.ts": "export {}\n"})
            project.git("switch", "-q", "main")
            project.commit(documents())
            project.git("switch", "-q", "change")
            code, said = project.run("plan-first.sh", "guard", "main")
        self.assertEqual(code, 2, said)
        self.assertIn("Bring the branch up to date", said)


if __name__ == "__main__":
    unittest.main()
