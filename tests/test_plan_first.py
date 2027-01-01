"""The stage check, run on made-up projects.

Intent: the owner approves a stage by merging its document, and until the build plan is merged a
pull request with product code fails. The first eight cases are the ones the plan names.
"""

import concurrent.futures
import itertools
import unittest

from project import APPROVED, CHECK, DRAFT, ENDS_THE_TABLE, OLD_CODE, ROW_FORMS, Project, documents, joined_documents, written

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


class ThePlanOfACommit(unittest.TestCase):
    """Intent: a check that cannot read its input refuses, so a commit that is not there is no plan without rules."""

    def test_a_name_that_is_no_commit_stops_the_check(self):
        with Project(documents()) as project:
            for name in ("gone", "HEAD:docs"):
                for word in ("rules", "pieces", "due"):
                    with self.subTest(name=name, word=word):
                        self.assertEqual(
                            project.run("plan-first.sh", word, name), (2, f"plan-first: {name} is not a commit\n")
                        )
                with self.subTest(name=name, word="proofs.sh"):
                    code, said = project.run("proofs.sh", env={"NEW_PROJECT_PLAN": name})
                    self.assertEqual((code, said), (2, f"plan-first: {name} is not a commit\n"))


class EveryRowGitHubDraws(unittest.TestCase):
    """Rule: each row that GitHub draws in the table of rules or pieces is read, or the check refuses the document.

    Intent: AGENTS.md, "A check that cannot read its input refuses". A rule in a row without its first "|", or
    behind a comment that never closed, was left out without a word, and so was the proof a finished piece owed.
    """

    READ = {"between its |", "no first |", "no last |", "no outer |", "indented, no first |", "after an empty line, no first |"}
    HIDDEN = {"in a comment", "in a comment of one line", "in a code block"}

    def test_every_two_rows_in_every_form(self):
        """Bounded: rules R1 and R2, each in every form, above a plain R3, under a header with and without its outer |."""
        headers = ("| Rule | In plain words | Tool |\n|---|---|---|\n", "Rule | In plain words | Tool\n---|---|---\n")
        mixes = list(itertools.product(headers, ROW_FORMS, ROW_FORMS))
        with Project() as project:
            for header, first, second in mixes:
                rows = "".join(
                    written(form, rule, "The shop keeps this promise. | Lean")
                    for form, rule in ((first, "R1"), (second, "R2"), ("between its |", "R3"))
                )
                project.write({"docs/ARCHITECTURE.md": f"# Design\n\n{APPROVED}\n## Rules to prove\n\n{header}{rows}"
                               "\n## Risks\n\n<!-- One line for each. -->\n"})
                read, hidden = self.READ, self.HIDDEN
                if first in ENDS_THE_TABLE:
                    hidden = hidden | {"no | at all"}
                if first == second == "in a code block that never closes":
                    # The second one closes the first, with R1 in it.
                    read, hidden = {second}, {first}
                with self.subTest(header=header[:6], R1=first, R2=second):
                    code, said = project.run("plan-first.sh", "rules")
                    if first in read | hidden and second in read | hidden:
                        listed = ["R1"] * (first in read - hidden) + ["R2"] * (second in read) + ["R3"]
                        self.assertEqual((code, [line.split("\t")[0] for line in said.splitlines()]), (0, listed), said)
                    else:
                        self.assertEqual(code, 2, said)
        self.assertEqual(len(mixes), 578)

    def test_a_finished_piece_owes_its_proof_however_its_row_is_written(self):
        files = documents()
        plan = files["docs/BUILD-PLAN.md"].replace("| [ ] | 3 |", "[x] | 3 |")
        with Project({**files, "docs/BUILD-PLAN.md": plan}) as project:
            self.assertEqual(project.run("plan-first.sh", "due"), (0, "R2\t3\n"))

    def test_code_of_a_rule_without_its_first_pipe_waits_for_the_proof(self):
        files = joined_documents()
        rule_2 = "| R2 | An order ships only after it is paid. |"
        self.assertIn(rule_2, files["docs/ARCHITECTURE.md"])
        files["docs/ARCHITECTURE.md"] = files["docs/ARCHITECTURE.md"].replace(rule_2, rule_2[2:])
        with Project({**OLD_CODE, **CHECK, **files}) as project:
            project.branch({"src/dock.py": "2\n"})
            code, said = project.run("plan-first.sh", "guard", "main")
        self.assertEqual(code, 1, said)
        self.assertIn("touches src/dock.py, and its rule R2 has no proof yet", said)

    def test_the_refusal_names_the_line(self):
        table = "## Pieces\n\n| # | Done | Piece | Rules |\n|---|---|---|---|\n| 1 | [x] | Refund | R1 |\n"
        for text, words in {
            f"<!-- draft\n{table}": "docs/BUILD-PLAN.md line 1 opens a comment that never closes",
            f"{table}<!-- later\n| 2 | [x] | Ship | R2 |\n<!-- note -->\n": "line 6 opens a comment that is still open where line 8 opens another",
            f"{table}<!-- later\n\n```mermaid\nflowchart LR\n  1 --> 2\n```\n": "line 6 opens a comment that ends inside a code block",
            f"{table}| 2 | [x] | Ship | R2 | <!-- later\n-->\n": "line 6 opens a comment inside a row and does not close it there",
            f"{table}\nNext: <!-- ship\n\n| 2 | [x] | Ship | R2 |\n\nPaid --> shipped\n": "line 7 opens a comment inside a text and does not close it there",
            f"Text <!-- later\n## Pieces\nPaid --> shipped\n\n{table[11:]}": "line 1 opens a comment inside a text and does not close it there",
            f"## Pieces\nText <!-- later\n{table[11:]}-->\n": "line 2 opens a comment inside a text and does not close it there",
            f"{table}\n~~~\n| 2 | [x] | Ship | R2 |\n": "docs/BUILD-PLAN.md line 7 opens a code block that never closes",
        }.items():
            with self.subTest(words=words), Project({"docs/BUILD-PLAN.md": text}) as project:
                code, said = project.run("plan-first.sh", "pieces")
                self.assertEqual(code, 2, said)
                self.assertIn(words, said)

    def test_text_beside_the_table_is_no_row(self):
        """Intent: a document that GitHub draws well is not refused for a list, a note or a command near its table."""
        table = "## Pieces\n\n| # | Done | Piece | Rules |\n|---|---|---|---|\n| 1 | [x] | Refund | R1 |\n"
        for beside in (
            "- Piece 1 came first.\n",
            "1. Piece 1 came first.\n",
            "> Piece 1 came first.\n",
            "---\nPiece 1 came first.\n",
            "<!-- Piece 1\ncame first. -->\nPiece 1 came first.\n",
            "```sh\nls | sort\n```\nPiece 1 came first.\n",
            "</details>\n",
            "### Why this order\nPiece 1 came first.\n",
            "\nPiece 1 came first <!-- as the\nowner asked --> of all.\n",
            "\nRun `ls | sort` and write \\| for a bar.\n",
        ):
            with self.subTest(beside=beside), Project({"docs/BUILD-PLAN.md": table + beside}) as project:
                self.assertEqual(project.run("plan-first.sh", "pieces"), (0, "1\tdone\tR1\tRefund\n"))

    def test_a_joined_line_behind_a_comment_left_open(self):
        """Intent: such a project would be judged as one that never joined, and its rules' code would be free."""
        for size, after, words in (
            ("Size: medium\n<!-- for now\n", "", "VISION.md line 5 opens a comment that never closes"),
            ("Size: medium <!-- for now\n", "\nPaid --> shipped\n", "VISION.md line 4 opens a comment inside a text"),
        ):
            files = joined_documents()
            self.assertIn("Size: medium\nJoined:", files["VISION.md"])
            files["VISION.md"] = files["VISION.md"].replace("Size: medium\n", size) + after
            with self.subTest(size=size), Project({**OLD_CODE, **CHECK, **files}) as project:
                project.branch({"src/refund.py": "2\n", **project.edit("docs/BUILD-PLAN.md", *TICK_1)})
                code, said = project.run("plan-first.sh", "guard", "main")
                self.assertEqual(code, 2, said)
                self.assertIn(words, said)


class EveryTableOfASection(unittest.TestCase):
    """Rule: each table that stands under a heading with "Rules to prove" or "Pieces", or under a sub-heading of it,
    is read, or the check refuses the document. A table under any other heading is no table of rules.

    Intent: AGENTS.md, "A check that cannot read its input refuses". The check stopped at the first heading after a
    table, so a rule in a second table under a sub-heading was left out without a word.

    The words in a first-level heading may be the project's name, such as "Masterpieces". Under it, a table that lacks
    the columns counts only straight below that heading.
    """

    HEADER = "| Rule | In plain words | Tool |\n|---|---|---|\n"
    OTHER = "| Risk | Answer |\n|---|---|\n| Rain | A tent. |\n"

    def judge(self, project, headings):
        parts, above, listed, refused = [], [], [], False
        for number, (level, named, table) in enumerate(headings, 1):
            parts.append(f"{'#' * level} {'Rules to prove' if named else 'Stock'}\n")
            above = [one for one in above if one[0] < level] + [(level, named)]
            if table == "rules":
                parts.append(f"{self.HEADER}| R{number} | The shop keeps this promise. | Lean |\n")
                if any(words for _, words in above):
                    listed.append(f"R{number}")
            elif table == "other":
                parts.append(self.OTHER)
                refused = refused or named or any(words and deep > 1 for deep, words in above)
        project.write({"docs/ARCHITECTURE.md": DRAFT + "\n" + "\n".join(parts)})
        code, said = project.run("plan-first.sh", "rules")
        got = (code, [line.split("\t")[0] for line in said.splitlines()] if code == 0 else [])
        return headings, got, (2, []) if refused else (0, listed), said

    def test_every_three_headings(self):
        """Bounded: three headings, each of level 1 to 3, with or without the words. The second stands above no table, a
        table of rules or another one, and the third above a table of rules or another one."""
        heading = lambda *tables: list(itertools.product((1, 2, 3), (True, False), tables))
        mixes = list(itertools.product(heading("none"), heading("none", "rules", "other"), heading("rules", "other")))

        def share(number):
            with Project() as project:
                return [self.judge(project, headings) for headings in mixes[number::8]]

        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            judged = [one for part in pool.map(share, range(8)) for one in part]
        for headings, got, expected, said in judged:
            with self.subTest(headings=headings):
                self.assertEqual(got, expected, said)
        self.assertEqual(len(judged), 1296)

    def test_a_finished_piece_under_a_sub_heading_owes_its_proof(self):
        table = "| # | Done | Piece | Rules |\n|---|---|---|---|\n"
        text = f"## Pieces\n\n{table}| 1 | [ ] | Refund | R1 |\n\n### Shipping\n\n{table}| 2 | [x] | Ship | R2 |\n"
        with Project({"docs/BUILD-PLAN.md": text}) as project:
            self.assertEqual(project.run("plan-first.sh", "due"), (0, "R2\t2\n"))

    def test_a_table_under_a_sub_heading_counts_whatever_stands_before_it(self):
        table = f"{self.HEADER}| R1 | Stock is never below zero. | Lean |\n"
        for before in (
            "## Rules to prove\n\nNone: it shows one page.\n\n### Stock\n\n",
            f"# Shop - rules to prove\n\n## Stock\n\n{self.OTHER}\n",
        ):
            with self.subTest(before=before), Project({"docs/ARCHITECTURE.md": before + table}) as project:
                self.assertEqual(project.run("plan-first.sh", "rules"), (0, "R1\tLean\tStock is never below zero.\n"))

    def test_the_refusal_names_the_line(self):
        text = f"## Rules to prove\n\n{self.HEADER}\n```text\na\nb\n```\n\n### Stock\n\n{self.OTHER}"
        with Project({"docs/ARCHITECTURE.md": text}) as project:
            code, said = project.run("plan-first.sh", "rules")
        self.assertEqual(code, 2, said)
        self.assertIn('docs/ARCHITECTURE.md line 13 starts a table under "rules to prove" that has no column named "rule"', said)

    def test_the_code_of_a_rule_under_a_sub_heading_waits_for_the_proof(self):
        """The rule stands under a section, and under a title that holds the words."""
        covered = "| Rule | In plain words | Tool | Covers |\n|---|---|---|---|\n| R3 | The screen never shows a wrong amount. | Lean | src/ui.py |\n"
        uncovered = f"{self.HEADER}| R3 | The screen never shows a wrong amount. | Lean |\n"
        for title in ("# Shop - design", "# Shop - rules to prove"):
            for table, code, words in (
                (covered, 1, "touches src/ui.py, and its rule R3 has no proof yet"),
                (uncovered, 2, 'has no column named "covers"'),
            ):
                files = joined_documents()
                design = files["docs/ARCHITECTURE.md"]
                self.assertIn("# Shop - design\n", design)
                if title != "# Shop - design":
                    design = design.replace("# Shop - design", title).replace("## 10.1 Rules to prove\n", "")
                files["docs/ARCHITECTURE.md"] = f"{design}\n### Screen\n\n{table}"
                with self.subTest(title=title, words=words), Project({**OLD_CODE, **CHECK, **files}) as project:
                    project.branch({"src/ui.py": "2\n"})
                    got, said = project.run("plan-first.sh", "guard", "main")
                    self.assertEqual(got, code, said)
                    self.assertIn(words, said)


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


INSIDE = {
    "docs/PRD.md": "docs/internal/prd.md",
    "docs/ARCHITECTURE.md": "docs/internal/architecture.md",
    "docs/BUILD-PLAN.md": "docs/internal/build-plan.md",
}


def inside(files):
    """The same project with its documents in docs/internal/."""
    return {INSIDE.get(name, name): text for name, text in files.items()}


class TheTwoPlaces(unittest.TestCase):
    """Intent: a project keeps its documents in docs/ or in docs/internal/, and a move from one to the other in a
    pull request loses no rule, approval or piece."""

    CODE = {"src/app.ts": "export {}\n"}

    def move(self, edit=lambda files: files, code=None, start=documents, back=False):
        """Judges the change that moves every document, with its edits and code."""
        before, after = start(), edit({name: text.replace(*TICK_1) for name, text in start().items()})
        if back:
            before = inside(before)
        else:
            after = inside(after)
        gone = {name: None for name in before if name not in after}
        with Project({**CHECK, **OLD_CODE, **before}) as project:
            project.branch({**after, **gone, **(code or {})})
            return project.run("plan-first.sh", "guard", "main")

    def test_every_stage_in_either_place(self):
        for place in (dict, inside):
            files = list(place(documents()).items())
            for approved in range(4):
                name, text = files[approved]
                merged = dict(files[:approved])
                stage = f"Stage {approved + 1} "
                with self.subTest(name=name), Project({"README.md": "Shop\n", **merged}) as project:
                    project.branch({name: text.replace(APPROVED, DRAFT)})
                    self.assertRegex(project.run("plan-first.sh", "status")[1], f"{stage}.*: drafting {name}")
                    self.assertIn(f"Next approval: {name}.", project.run("plan-first.sh", "guard", "main")[1])
                    project.commit({name: text})
                    said = project.run("plan-first.sh", "status")[1]
                    self.assertRegex(said, f"{stage}.*: waiting for the owner to merge {name}")
                    project.commit(self.CODE)
                    code, said = project.run("plan-first.sh", "guard", "main")
                    self.assertEqual(code, 1, said)
                    self.assertIn(f"{name} is not approved on main", said)
            with self.subTest("build", place=place), Project(dict(files)) as project:
                plan = files[3][0]
                project.branch({**self.CODE, plan: files[3][1].replace(*TICK_1)})
                code, said = project.run("plan-first.sh", "guard", "main")
                self.assertEqual(code, 0, said)
                self.assertIn("Stage 5 Build: next is piece 2", project.run("plan-first.sh", "status")[1])
                project.commit({plan: None})
                self.assertIn(f"{plan}", project.run("plan-first.sh", "status", "main")[1].splitlines()[3])

    def test_a_move_loses_nothing(self):
        for back in (False, True):
            for start in (documents, joined_documents):
                with self.subTest(back=back, start=start.__name__):
                    code, said = self.move(code={"src/ui.py": "2\n"}, start=start, back=back)
                    self.assertEqual(code, 0, said)
        with Project(documents()) as project:
            before = [project.run("plan-first.sh", *words)[1] for words in (["rules"], ["pieces"], ["status"])]
            project.branch({**{name: None for name in INSIDE}, **inside(documents())})
            after = [project.run("plan-first.sh", *words)[1] for words in (["rules"], ["pieces"], ["status"])]
        self.assertEqual(before[:2], after[:2])
        self.assertEqual(before[2].splitlines()[-1], after[2].splitlines()[-1])
        self.assertEqual([line.split()[-1] for line in after[2].splitlines()[:4]], ["approved"] * 4)

    def test_a_move_that_loses_something_is_refused(self):
        design, plan = "docs/ARCHITECTURE.md", "docs/BUILD-PLAN.md"
        rule_2 = "| R2 | An order ships only after it is paid. | TLA+ |\n"
        piece_3 = "| [ ] | 3 | Ship an order | 1 | R2 | unit tests | the check passes |\n"
        for name, old, new, word in [
            (design, rule_2, "", "Rule R2 is gone"),
            (design, "only after it is paid", "after it is packed", "Rule R2 was changed"),
            (plan, piece_3, "", "Piece 3 is gone"),
            (plan, "| R1 |", "| none |", "Piece 2 no longer names rule R1"),
        ]:
            with self.subTest(word=word):
                code, said = self.move(lambda files: {**files, name: files[name].replace(old, new)}, self.CODE)
                self.assertEqual(code, 1, said)
                self.assertIn(word, said)

    def test_a_move_does_not_approve(self):
        """The moved documents were drafts, so the change that moves and approves them may bring no code."""
        draft = lambda: {**documents(DRAFT), "VISION.md": documents()["VISION.md"]}
        code, said = self.move(lambda _: documents(), self.CODE, start=draft)
        self.assertEqual(code, 1, said)
        self.assertIn("docs/internal/prd.md is not approved on main", said)

    def test_one_document_in_both_places_is_refused(self):
        for old, new in INSIDE.items():
            # An empty one counts too: nobody can tell which one is meant.
            for text in (documents()[old], ""):
                with self.subTest(new=new, text=text), Project(documents()) as project:
                    project.branch({new: text})
                    for words in (["guard", "main"], ["status"], ["rules"], ["pieces"], ["due"], ["rules", "HEAD"]):
                        code, said = project.run("plan-first.sh", *words)
                        self.assertEqual(code, 2, (words, said))
                        self.assertIn(f"{old} and {new} are both there", said)
                    code, said = project.run("proofs.sh")
                    self.assertEqual(code, 2, said)
                    project.commit({new: None})
                    self.assertEqual(project.run("plan-first.sh", "guard", "main")[0], 0)

    def test_a_small_idea_has_no_second_place(self):
        """Its one document is VISION.md, so others with these names are its own."""
        with Project({"VISION.md": SMALL}) as project:
            project.branch({"docs/PRD.md": "Old\n", "docs/internal/prd.md": "New\n"})
            self.assertEqual(project.run("plan-first.sh", "guard", "main")[0], 0)


class ReadEveryTime(unittest.TestCase):
    """Intent: a list the check cannot find is refused in every change, not only in the one that approves it."""

    def test_an_approved_document_keeps_its_list(self):
        design, plan = "docs/ARCHITECTURE.md", "docs/BUILD-PLAN.md"
        alone = documents()
        alone[design] = alone[design].replace("Rules to prove", "Rules to prove\n\nNone: one page.\n\n## Old").split("## Old")[0]
        alone[plan] = alone[plan].replace("| R1 |", "| none |").replace("| R2 |", "| none |")
        for base, name, old, new, word in [
            (documents(), plan, "## Pieces", "## Parts", f'{plan} needs a "Pieces" table'),
            (alone, design, "None: one page.", "", f'{design} needs a "Rules to prove" section'),
        ]:
            lost = {**base, name: base[name].replace(old, new)}
            self.assertNotEqual(lost, base)
            # The second project lost it before this check looked.
            for start, change in ((base, lost), (lost, {"src/app.ts": "export {}\n"})):
                with self.subTest(word=word, change=sorted(change)), Project(start) as project:
                    project.branch(change)
                    code, said = project.run("plan-first.sh", "guard", "main")
                    self.assertEqual(code, 1, said)
                    self.assertIn(word, said)


class Joining(unittest.TestCase):
    """Intent: a project that already has code goes through the same stages, and joining never stops its work."""

    def join(self, edits=(), extra=None, start=None):
        with Project({**OLD_CODE, "docs/notes.md": "Notes\n", **(start or {})}) as project:
            files = {**joined_documents(), **CHECK, **(extra or {})}
            for name, old, new in edits:
                self.assertIn(old, files[name])
                files[name] = files[name].replace(old, new)
            project.branch(files)
            return project.run("plan-first.sh", "guard", "main")

    def test_the_documents_and_the_check_go_in_together(self):
        code, said = self.join()
        self.assertEqual(code, 0, said)

    def test_the_last_document_brings_the_check(self):
        merged = {k: v for k, v in joined_documents().items() if k != "docs/BUILD-PLAN.md"}
        code, said = self.join(start=merged)
        self.assertEqual(code, 0, said)

    def test_what_the_joining_change_is_refused_for(self):
        vision, design, plan = "VISION.md", "docs/ARCHITECTURE.md", "docs/BUILD-PLAN.md"
        refund = "`src/refund.py`"
        for edits, extra, code, word in [
            ([], {"src/ui.py": "2\n"}, 1, "src/ui.py"),
            ([(design, refund, "src/refunds.py")], None, 1, "R1 covers src/refunds.py, which matches no code file"),
            ([(design, refund, "src/refund.py, lib/")], None, 1, "R1 covers lib/, which matches no code file"),
            ([(design, refund, "docs/notes.md")], None, 1, "R1 covers docs/notes.md, which matches no code file"),
            ([(design, refund, "../other")], None, 2, "Git cannot read the paths"),
            ([(design, refund, ":!src/ui.py")], None, 2, "R1 has a path that starts with a colon"),
            ([(design, refund, "")], None, 2, "R1 names no path under Covers"),
            ([(design, "| Covers |", "| Files |")], None, 2, 'no column named "covers"'),
            ([(vision, "Joined: 2026-12-27", "Joined: last week")], None, 2, 'a day after "Joined:"'),
            ([(vision, "Joined: 2026", "Joined:2026"), (design, refund, "lib/")], None, 1, "R1 covers lib/, which matches no code file"),
            ([(design, refund, "none")], None, 0, "ok"),
            ([(design, refund, "none"), (plan, "| [ ] | 2 |", "| [x] | 2 |")], None, 1, "R1 is named by a finished piece and covers none"),
        ]:
            with self.subTest(word=word, edits=edits):
                got, said = self.join(edits, extra)
                self.assertEqual(got, code, said)
                self.assertIn(word, said)

    def test_a_spec_that_the_projects_own_script_runs(self):
        """Intent: such a project can join with that spec's rule proved, as existing-code.md says."""
        spec, script = "docs/models/Order.tla", "scripts/check-models.sh"
        base = {**OLD_CODE, spec: "Order\n", script: f"tlc {spec}\n"}
        move = {spec: None, "proofs/tla/Order.tla": "Order\n", script: "tlc proofs/tla/Order.tla\n"}
        joining = {**joined_documents(), **CHECK, "proofs/tla/R2.cfg": "INVARIANT R2\n", "proofs/cases/R2.sh": "exit 0\n"}
        advice = f"Merge the change to these files before it, on its own:\n    {script}\n"
        for first, then, code, word in [
            ({}, {**move, **joining}, 1, advice),
            (move, joining, 0, "ok: this change holds planning files only"),
            # Here the base branch already refuses code, so that merge could not come first.
            (CHECK, {**move, **joining}, 1, f"nothing may be built yet. Not planning files:\n    {script}\n"),
        ]:
            with self.subTest(first=sorted(first)), Project(base) as project:
                project.commit(first)
                project.branch(then)
                got, said = project.run("plan-first.sh", "guard", "main")
                self.assertEqual(got, code, said)
                self.assertIn(word, said)

    def test_status_lets_the_work_go_on_until_the_check_is_in(self):
        """Once the base branch has the check, it refuses code, so "status" may not say that work goes on."""
        joining, stop = "its fixes and features go on as usual", "Build nothing yet"
        vision = joined_documents()["VISION.md"]
        for base, here, says, never in [
            (OLD_CODE, {"VISION.md": vision.replace(APPROVED, DRAFT)}, joining, stop),
            (OLD_CODE, {"VISION.md": vision}, joining, stop),
            ({**OLD_CODE, "VISION.md": vision}, {}, joining, stop),
            ({**OLD_CODE, **CHECK}, {"VISION.md": vision}, stop, joining),
            (OLD_CODE, {"VISION.md": documents()["VISION.md"]}, stop, joining),
        ]:
            with self.subTest(base=sorted(base), here=here), Project(base) as project:
                project.branch(here)
                code, said = project.run("plan-first.sh", "status")
                self.assertEqual(code, 0, said)
                self.assertIn(says, said)
                self.assertNotIn(never, said)

    def test_status_names_the_code_that_still_waits(self):
        with Project({**OLD_CODE, **CHECK, **joined_documents()}) as project:
            said = project.run("plan-first.sh", "status")[1]
            self.assertIn("  R1  src/refund.py\n  R2  src/ship/*.py,src/dock*\n", said)
            project.commit(project.edit("docs/BUILD-PLAN.md", "[ ]", "[x]"))
            said = project.run("plan-first.sh", "status")[1]
            self.assertIn("a fix or a feature needs no piece.", said)
            self.assertNotIn("R1", said)


class EveryMixAfterJoining(unittest.TestCase):
    """Rule: in a joined project, a change to code whose rule has no proof yet waits for that proof, and no
    other change waits. In a project that did not join, a change with code finishes a piece.

    Bounded: every mix of joined or not, R1 proved before or not, each set of the four code files touched, and the
    piece the change finishes, on the real script.
    """

    def judge(self, mix):
        joined, proved_before, touched, finishes = mix
        base = {**OLD_CODE, **CHECK, **(joined_documents() if joined else documents())}
        plan = base["docs/BUILD-PLAN.md"]
        if proved_before:
            plan = plan.replace("| [ ] | 2 |", "| [x] | 2 |")
        change = {name: "2\n" for name in touched}
        if finishes:
            change["docs/BUILD-PLAN.md"] = plan.replace(f"| [ ] | {finishes} |", f"| [x] | {finishes} |")
        with Project({**base, "docs/BUILD-PLAN.md": plan}) as project:
            project.branch(change)
            code, said = project.run("plan-first.sh", "guard", "main")
        unproved = {"src/refund.py"} if not proved_before and finishes != 2 else set()
        if finishes != 3:
            unproved |= {"src/ship/van.py", "src/dock.py"}
        finishes_one = finishes in (1, 3) or finishes == 2 and not proved_before
        passes = not unproved & set(touched) if joined else finishes_one
        return mix, code, 0 if passes else 1, said

    def test_every_mix(self):
        touches = [mix for size in range(1, 5) for mix in itertools.combinations(OLD_CODE, size)]
        mixes = list(itertools.product((True, False), (True, False), touches, (None, 1, 2, 3)))
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            for mix, code, expected, said in pool.map(self.judge, mixes):
                with self.subTest(mix=mix):
                    self.assertEqual(code, expected, said)
        self.assertEqual(len(mixes), 240)


class AfterJoining(unittest.TestCase):
    """Intent: a change cannot take code out from under an unproved rule and edit it in one go."""

    def change(self, files, edits=(), base=None):
        with Project({**OLD_CODE, **CHECK, **(base or joined_documents())}) as project:
            files = dict(files)
            for name, old, new in edits:
                text = files.get(name) or (project.path / name).read_text()
                self.assertIn(old, text)
                files[name] = text.replace(old, new)
            project.branch(files)
            return project.run("plan-first.sh", "guard", "main")

    def test_changes_that_try_to_free_themselves(self):
        design = "docs/ARCHITECTURE.md"
        refund, ui = "`src/refund.py`", {"src/ui.py": "2\n"}
        off_the_list = (design, refund, "src/ui.py")
        moved = {"src/refund.py": None, "src/money.py": "1\n"}
        added = (design, "src/dock* |", "src/dock* |\n| R3 | The screen never shows a wrong amount. | Lean | src/ui.py |")
        named = ("docs/BUILD-PLAN.md", "| 1 | R2 |", "| 1 | R2, R3 |")
        for files, edits, code, word in [
            ({"src/refund.py": "2\n"}, [off_the_list], 1, "touches src/refund.py, and its rule R1 has no proof yet"),
            (ui, [(design, refund, "src/dock.py")], 1, "R1 no longer covers src/refund.py"),
            (ui, [(design, refund, "none")], 1, "R1 no longer covers src/refund.py"),
            (ui, [(design, refund, "src/refund.py, src/dock.py")], 0, "ok"),
            (ui, [added, named], 1, "touches src/ui.py, and its rule R3 has no proof yet"),
            (moved, [(design, refund, "src/money.py")], 1, "R1 has no proof yet"),
            (moved, [], 1, "R1 covers src/refund.py, which matches no code file"),
            ({"src/ship/bike.py": "1\n"}, [], 1, "touches src/ship/bike.py, and its rule R2"),
            ({}, [(design, refund, "src/dock.py")], 0, "ok"),
        ]:
            with self.subTest(files=files, edits=edits):
                got, said = self.change(files, edits)
                self.assertEqual(got, code, said)
                self.assertIn(word, said)

    def test_a_change_cannot_mark_its_own_project_joined(self):
        """Intent: the line is read on the base branch only."""
        joined = joined_documents()
        mine = {name: joined[name] for name in ("VISION.md", "docs/ARCHITECTURE.md")}
        code, said = self.change({"src/ui.py": "2\n", **mine}, base=documents())
        self.assertEqual(code, 1, said)
        self.assertIn("marks no piece done", said)

    def test_a_hidden_joined_line_does_not_count(self):
        base = documents()
        base["VISION.md"] += "\n<!--\nJoined: 2026-12-27\n-->\n"
        code, said = self.change({"src/ui.py": "2\n"}, base=base)
        self.assertEqual(code, 1, said)
        self.assertIn("marks no piece done", said)

    def test_a_joined_project_keeps_its_rules_and_pieces(self):
        rule_1 = "| R1 | A customer never gets back more than they paid. | Lean | `src/refund.py` |\n"
        code, said = self.change(
            {"src/ui.py": "2\n"}, [("docs/ARCHITECTURE.md", rule_1, ""), ("docs/BUILD-PLAN.md", "| R1 |", "| none |")]
        )
        self.assertEqual(code, 1, said)
        self.assertIn("Rule R1 is gone", said)
        self.assertIn("Piece 2 no longer names rule R1", said)


if __name__ == "__main__":
    unittest.main()
