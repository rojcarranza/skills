"""Rules checked at once and proofs used again, run with the real scripts.

Intent, from the owner's request for a faster check: several rules at once, sized to the computer; a proof's result
used again only when every file it reads, the tools' versions, the settings and the script are byte for byte those of a
run that passed, and any doubt runs it; every rule's cases always run; each rule's seconds are printed; an option runs
everything; and one failing rule among several still refuses the push.
"""

import concurrent.futures
import contextlib
import itertools
import os
import pathlib
import re
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

from project import CHECK, ENV, ROOT, SKILL, Project, documents, tlc
from test_proofs import PLAN, PROOF, R1, R2, TOOLS, shop
from test_proofs import setUpModule  # noqa: F401  fetches the tools

SPEC = "proofs/tla/Order.tla"
MODELS = ROOT / "proofs" / "tla"
STARTER = SKILL / "assets" / "proofs"
# The cases write down that they ran, outside the project's files.
CASES = {
    "proofs/cases/R1.sh": 'echo R1 >>"$CASES_LOG"\nexec sh bin/refund.sh\n',
    "proofs/cases/R2.sh": 'echo "R2 $NEW_PROJECT_FRESH" >>"$CASES_LOG"\n',
}


@contextlib.contextmanager
def tools():
    """A tools folder of its own, with the tools that the first run fetched, so it holds no saved proof."""
    with tempfile.TemporaryDirectory(prefix="tools-") as folder:
        for name in ("elan", *(p.name for p in pathlib.Path(TOOLS).glob("tla2tools-*.jar"))):
            if (pathlib.Path(TOOLS) / name).exists():
                os.symlink(pathlib.Path(TOOLS) / name, f"{folder}/{name}")
        yield pathlib.Path(folder)


def environment(folder, **more):
    return {**ENV, "CI": "", "NEW_PROJECT_TOOLS": str(folder), "CASES_LOG": f"{folder}/cases.log", **more}


def check(where, env, *args):
    """The project's own copy of the check, so that a test can change it."""
    done = subprocess.run(["sh", "scripts/proofs.sh", *args], cwd=where, env=env, capture_output=True, text=True)
    return done.returncode, done.stdout + done.stderr


def lines(said):
    """Each rule's line, by its rule."""
    return {found[1]: found[0] for found in re.finditer(r"^(?:ok|REFUSED|later) +(R\d+) .*$", said, re.M)}


def how(said):
    """Whether each rule's proof ran or was reused."""
    return {rule: match[1] for rule, line in lines(said).items() if (match := re.search(r"\[proof (ran|reused)", line))}


def stub(folder, name, text, path=None):
    """A program that stands ahead of the real one, whose path it gets as $REAL."""
    folder.mkdir(exist_ok=True)
    (folder / name).write_text(f"#!/bin/sh\nREAL='{shutil.which(name, path=path)}'\n{text}")
    (folder / name).chmod(0o755)
    return f"{folder}{os.pathsep}{os.environ['PATH']}"


def with_lake(folder):
    """The path with the tools folder's Lean, for a test that stands in for lake or runs it."""
    return f"{folder}/elan/bin{os.pathsep}{os.environ['PATH']}"


class TheSpec(unittest.TestCase):
    """Rule R13 of VISION.md. proofs/tla/SavedProofs.tla holds it for every order of two checks, edits, one update of
    the tools and stops. scripts/proofs.sh takes one broken setup for each rule, so the others run here."""

    def tlc(self, config):
        return tlc(TOOLS, MODELS / "SavedProofs.tla", (MODELS / config).read_text())

    def test_the_rule_holds_and_each_step_that_keeps_it_is_needed(self):
        broken = ["R13.broken.cfg", *sorted(p.name for p in MODELS.glob("SavedProofs.*.cfg"))]
        self.assertEqual(broken[1:], [f"SavedProofs.{step}.cfg" for step in
                                      ("AsksTools", "MovesWhole", "NamesClone", "reached")])
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            good, *others = pool.map(self.tlc, ["R13.cfg", *broken])
        self.assertIn("No error has been found", good)
        for config, said in zip(broken, others):
            wanted = "NothingIsReused" if "reached" in config else "R13"
            self.assertIn(f"Error: Invariant {wanted} is violated", said, config)

    def test_a_stopped_check_leaves_nothing_in_any_order_and_needs_each_step(self):
        """proofs/tla/CheckStops.tla, on up to four programs. TheStop plays its orders on the script."""
        right = (MODELS / "CheckStops.cfg").read_text()
        broken = [right.replace(f"{step} = TRUE", f"{step} = FALSE") for step in re.findall(r"(\w+) = TRUE", right)]
        self.assertEqual(len(broken), 4)
        reached = right.replace("StopsAll", "NothingIsLate")
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            good, late, *others = pool.map(lambda config: tlc(TOOLS, MODELS / "CheckStops.tla", config), [right, reached, *broken])
        self.assertIn("No error has been found", good)
        self.assertIn("Error: Invariant NothingIsLate is violated", late)
        for config, said in zip(broken, others):
            self.assertIn("Error: Invariant StopsAll is violated", said, config)


class ReusedOnlyWhenNothingChanged(unittest.TestCase):
    """Bounded: every file, tool and setting that the two starter proofs depend on, changed by one byte each. Each
    change is made in a worktree of its own, which is also where a push hook runs the check."""

    # What is changed, the text that is swapped, and the rules whose proof has to run again.
    FILES = {
        "a spec": (SPEC, "one order, from", "one order; from", {"R2"}),
        "a config": (R2, "ends on purpose", "ends on Purpose", {"R2"}),
        "a broken config": ("proofs/tla/R2.broken.cfg", "is left out", "is Left out", {"R2"}),
        "a Lean proof": (R1, "An example", "an example", {"R1"}),
        "a Lean file that a proof imports": ("proofs/Rules/Cent.lean", "one cent", "One cent", {"R1"}),
        "Lean's build": ("proofs/lakefile.toml", 'name = "proofs"', 'name = "proof5"', {"R1"}),
        "Lean's version": ("proofs/lean-toolchain", "\n", "\n\n", {"R1"}),
        "Lean's list of packages": ("proofs/lake-manifest.json", '"proofs"', '"proof5"', {"R1"}),
        "the script": ("scripts/proofs.sh", "The proof check of", "the proof check of", {"R1", "R2"}),
        "a spec that no proof reads": ("proofs/tla/Other.tla", "nothing", "Nothing", set()),
        "a Lean file that no proof imports": ("proofs/Rules/Other.lean", "nothing", "Nothing", set()),
        "a case": ("proofs/cases/R1.txt", "1000 0 999", "1000 0 998", set()),
    }

    @classmethod
    def setUpClass(cls):
        cls.stack = contextlib.ExitStack()
        cls.addClassCleanup(cls.stack.close)
        cls.folder = cls.stack.enter_context(tools())
        files = {**shop(), **CHECK, **CASES,
                 "proofs/Rules/Cent.lean": "/-- one cent -/\ndef cent : Nat := 1\n",
                 "proofs/Rules/Other.lean": "-- nothing\n",
                 "proofs/lake-manifest.json": '{"version": "1.1.0", "packagesDir": ".lake/packages", "packages": [], "name": "proofs", "lakeDir": ".lake"}\n',
                 "proofs/tla/Other.tla": "---- MODULE Other ----\n\\* nothing\n====\n"}
        files[R1] = "import Rules.Cent\n" + files[R1]
        cls.project = cls.stack.enter_context(Project(files))
        # Each says another version when a test names the question, and is the real program otherwise.
        other = 'if [ "$*" = "$ASKED" ]; then "$REAL" "$@" 2>&1 | sed "s/[0-9]/7/g"; exit; fi\nexec "$REAL" "$@"\n'
        stub(cls.folder / "stub", "java", other)
        stub(cls.folder / "stub", "lake", other, with_lake(cls.folder))
        cls.path = f"{cls.folder}/stub{os.pathsep}{with_lake(cls.folder)}"
        cls.env = environment(cls.folder, PATH=cls.path, ASKED="")
        code, cls.first = check(cls.project.path, cls.env)
        assert code == 0, cls.first

    def tree(self, name):
        path = self.folder / f"tree-{name}"
        self.project.git("worktree", "add", "-q", "--detach", str(path))
        return path

    def test_a_first_run_runs_each_proof_and_says_its_seconds(self):
        self.assertEqual(how(self.first), {"R1": "ran", "R2": "ran"})
        for line in lines(self.first).values():
            self.assertRegex(line, r"\[proof ran in \d+ s; cases ran in \d+ s\]$")

    def test_one_changed_byte_runs_the_proofs_that_depend_on_it(self):
        # Before the pool: Git adding two worktrees at once can read the other's half-written one, and then fails.
        trees = [self.tree(re.sub(r"\W", "-", file)) for file, *_ in self.FILES.values()]

        def changed(change, tree):
            file, old, new, _ = change
            text = (tree / file).read_text()
            self.assertEqual(text.count(old), 1, file)
            (tree / file).write_text(text.replace(old, new))
            return check(tree, self.env)

        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            for (name, change), (code, said) in zip(self.FILES.items(), pool.map(changed, self.FILES.values(), trees)):
                with self.subTest(name):
                    self.assertEqual(how(said), {rule: "ran" if rule in change[3] else "reused" for rule in ("R1", "R2")}, said)
                    self.assertEqual(code, 0, said)

    def test_another_tool_version_or_setting_runs_the_proof(self):
        changes = {
            "Java": ({"ASKED": "-version"}, {"R2"}),
            "Lake": ({"ASKED": "--version"}, {"R1"}),
            "Lean": ({"ASKED": "env lean --version"}, {"R1"}),
            "a setting of Lean": ({"ELAN_TOOLCHAIN": (STARTER / "lean-toolchain").read_text().strip()}, {"R1"}),
            "a setting of Java": ({"JAVA_TOOL_OPTIONS": "-Xmx2g"}, {"R2"}),
        }
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            answers = pool.map(lambda change: check(self.project.path, {**self.env, **change[0]}), changes.values())
            for (name, (_, again)), (code, said) in zip(changes.items(), answers):
                with self.subTest(name):
                    self.assertEqual(how(said), {rule: "ran" if rule in again else "reused" for rule in ("R1", "R2")}, said)
                    self.assertEqual(code, 0, said)

    def test_the_cases_always_run(self):
        """A reused proof is held against the program as it is now, also when the project's own build is of another text."""
        tree = self.tree("cases")
        log = self.folder / "always.log"
        env = {**self.env, "CASES_LOG": str(log)}
        right = (tree / R1).read_text()
        (tree / R1).write_text(right.replace("min asked (paid - refunded)", "0").replace(PROOF, "  unfold refund; omega\n"))
        subprocess.run(["lake", "build", "+Rules.R1"], cwd=tree / "proofs", env=env, check=True, capture_output=True)
        (tree / R1).write_text(right)
        code, said = check(tree, env)
        self.assertEqual((code, how(said)), (0, {"R1": "reused", "R2": "reused"}), said)
        self.assertIn("12 cases agree with the shipped program", said)
        self.assertEqual(sorted(log.read_text().split()), ["R1", "R2"])
        (tree / "bin/refund.sh").write_text((tree / "bin/refund.sh").read_text().replace('-lt "$left"', '-le "$paid"'))
        (tree / "proofs/cases/R2.sh").write_text("echo shipped unpaid; exit 1\n")
        code, said = check(tree, env)
        self.assertEqual((code, how(said)), (1, {"R1": "reused", "R2": "reused"}), said)
        self.assertIn('Lean says "600", the shipped program says "601"', lines(said)["R1"])
        self.assertIn("failed the replay: shipped unpaid", lines(said)["R2"])

    def test_the_option_and_a_server_run_every_proof(self):
        """On a server a pull request's setup script runs first, and could have written the saved proof."""
        log = self.folder / "fresh.log"
        env = {**self.env, "CASES_LOG": str(log)}
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            fresh = pool.submit(check, self.project.path, env, "--fresh")
            server = pool.submit(check, self.tree("server"), {**self.env, "CI": "true"})
            for code, said in (fresh.result(), server.result()):
                self.assertEqual((code, how(said)), (0, {"R1": "ran", "R2": "ran"}), said)
        self.assertIn("R2 yes", log.read_text())

    def test_another_project_with_the_same_files_runs_its_proofs(self):
        files = {name: (self.project.path / name).read_text() for name in self.project.git("ls-files").split()}
        with Project(files) as other:
            code, said = check(other.path, self.env)
        self.assertEqual((code, how(said)), (0, {"R1": "ran", "R2": "ran"}), said)


class OnlyAWholePassIsSaved(unittest.TestCase):
    """The orders in which proofs/tla/SavedProofs.tla breaks without one of its steps, and results that are no pass."""

    def shop(self, **changes):
        files = {**shop(), **CHECK, **CASES, **changes}
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        return stack.enter_context(Project(files)).path, stack.enter_context(tools())

    def test_a_proof_that_failed_runs_again(self):
        broken = {R1: shop()[R1].replace(PROOF, "  sorry\n"), R2: shop()[R2].replace("AskPayment = TRUE", "AskPayment = FALSE")}
        project, folder = self.shop(**broken)
        for _ in range(2):
            code, said = check(project, environment(folder))
            self.assertEqual((code, how(said)), (1, {"R1": "ran", "R2": "ran"}), said)
            self.assertIn("the proof is unfinished (sorry)", said)
            self.assertIn("TLC refused it: Error: Invariant R2 is violated", said)

    def test_a_proof_edited_while_it_runs(self):
        """The spec is wrong when the check starts, right from just before TLC gets its files, and wrong again after."""
        right = shop()[SPEC]
        wrong = right.replace("(AskPayment => message > 0)", "TRUE")
        project, folder = self.shop(**{SPEC: wrong})
        (folder / "right").write_text(right)
        path = stub(folder / "stub", "cp", f'case "$*" in */proof/tla/) "$REAL" "{folder}/right" "{project}/{SPEC}" ;; esac\nexec "$REAL" "$@"\n')
        code, said = check(project, environment(folder, PATH=path), "R2")
        self.assertEqual((project / SPEC).read_text(), right)
        self.assertEqual((code, how(said)), (1, {"R2": "ran"}), said)
        (project / SPEC).write_text(wrong)
        code, said = check(project, environment(folder, PATH=path), "R2")
        self.assertEqual((code, how(said)), (1, {"R2": "ran"}), said)

    def test_a_tool_updated_while_a_proof_runs(self):
        project, folder = self.shop()
        version = folder / "version"
        version.write_text("1\n")
        path = stub(folder / "stub", "java", f'case "$*" in *run.cfg*) [ -e "{folder}/keep" ] || echo 2 >"{version}" ;; -version) cat "{version}" ;; esac\nexec "$REAL" "$@"\n')
        env = environment(folder, PATH=path)
        code, said = check(project, env, "R2")
        self.assertEqual((code, how(said)), (0, {"R2": "ran"}), said)
        self.assertIn("could not be saved", said)
        # As another check that read the old version before the update.
        (folder / "keep").touch()
        version.write_text("1\n")
        self.assertEqual(how(check(project, env, "R2")[1]), {"R2": "ran"})
        self.assertEqual(how(check(project, env, "R2")[1]), {"R2": "reused"})

    def test_a_damaged_result_is_not_used_and_is_replaced(self):
        """Bounded: each file that both kinds of saved proof hold, and Lean's compiled proof, missing, cut to half and
        with a byte changed, and one file more."""
        project, folder = self.shop()
        env = environment(folder)
        self.assertEqual(how(check(project, env)[1]), {"R1": "ran", "R2": "ran"})
        saved = {rule: next(p.parent for p in (folder / "saved").glob("*/inputs") if f"rule {rule} " in p.read_text())
                 for rule in ("R1", "R2")}
        ways = {
            "missing": lambda file: file.unlink(),
            "cut": lambda file: file.write_bytes(file.read_bytes()[: file.stat().st_size // 2]),
            "changed": lambda file: file.write_bytes(bytes([file.read_bytes()[0] ^ 1]) + file.read_bytes()[1:]),
        }
        tried = {
            "R1": list(itertools.product(["lib/Rules/R1.olean"], ways)),
            "R2": [*itertools.product(["inputs", "said", "sum"], ways), ("more", None)],
        }

        def damage(rule):
            """Each way for one rule. The check that follows saves the proof whole again."""
            answers = []
            for name, way in tried[rule]:
                file = saved[rule] / name
                if way:
                    ways[way](file)
                else:
                    file.write_text("x")
                answers.append((name, way, *check(project, env, rule), (saved[rule] / "more").exists()))
            return answers

        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            for rule, answers in zip(tried, pool.map(damage, tried)):
                for name, way, code, said, left in answers:
                    with self.subTest(rule=rule, file=name, way=way):
                        self.assertEqual((code, how(said)), (0, {rule: "ran"}), said)
                        self.assertFalse(left)
        code, said = check(project, env)
        self.assertEqual((code, how(said)), (0, {"R1": "reused", "R2": "reused"}), said)

    def test_a_check_stopped_while_it_saves(self):
        """The move into place is the last step, so a check that never gets there leaves nothing to use."""
        project, folder = self.shop()
        path = stub(folder / "stub", "mv", f'case "$*" in *saved/new.*) exit 1 ;; esac\nexec "$REAL" "$@"\n')
        for _ in range(2):
            code, said = check(project, environment(folder, PATH=path), "R2")
            self.assertEqual((code, how(said)), (0, {"R2": "ran"}), said)
            self.assertIn("could not be saved", said)
        self.assertTrue(list((folder / "saved").glob("new.R2.*/said")))

    def test_a_result_that_another_check_saved_meanwhile_stays_whole(self):
        """Just before the check moves its result into place, another has put the same one there."""
        project, folder = self.shop()
        path = stub(folder / "stub", "mv", 'case "$1" in *saved/new.*) [ -e "$2" ] || cp -R "$1" "$2" ;; esac\nexec "$REAL" "$@"\n')
        code, said = check(project, environment(folder, PATH=path))
        self.assertEqual((code, how(said)), (0, {"R1": "ran", "R2": "ran"}), said)
        code, said = check(project, environment(folder))
        self.assertEqual((code, how(said)), (0, {"R1": "reused", "R2": "reused"}), said)


class AnyDoubtRunsTheProof(unittest.TestCase):
    """Bounded: each way in which a Lean proof can read more than its own files. It runs each time and says why."""

    WAYS = {
        "a file read into a proof": ({R1: "def words := include_str \"../words.txt\"\n" + shop()[R1], "proofs/words.txt": "a\n"}, "can run a program"),
        "a command run in a proof": ({R1: shop()[R1] + "\n#eval refund 1 0 1\n"}, "can run a program"),
        "a module of Lean itself": ({R1: "import Lean.Data.Json\n" + shop()[R1]}, "uses the word import"),
        "the file of the whole library": ({R1: "import Rules\n" + shop()[R1], "proofs/Rules.lean": "def cent : Nat := 1\n",
                                           "proofs/lakefile.toml": shop()["proofs/lakefile.toml"].replace("Rules.+", "Rules.*")}, "uses the word import"),
        "two imports on a line": ({R1: "import Init import Init\n" + shop()[R1]}, "uses the word import"),
        "a build option": ({"proofs/lakefile.toml": shop()["proofs/lakefile.toml"] + 'srcDir = "."\n'}, "sets more than the names"),
        "a build that is a program": ({"proofs/lakefile.toml": None, "proofs/lakefile.lean":
                                       'import Lake\nopen Lake DSL\npackage proofs\nlean_lib Rules where globs := #[.submodules `Rules]\n'}, "is a program"),
    }

    def test_each_way(self):
        def twice(change):
            files = {**shop(), **CHECK, **CASES, **change[0]}
            with tools() as folder, Project({name: text for name, text in files.items() if text is not None}) as project:
                return [check(project.path, environment(folder), "R1") for _ in range(2)]

        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            for (name, (_, why)), answers in zip(self.WAYS.items(), pool.map(twice, self.WAYS.values())):
                for code, said in answers:
                    with self.subTest(name):
                        self.assertEqual((code, how(said)), (0, {"R1": "ran"}), said)
                        self.assertRegex(lines(said)["R1"], f"as each time: [^;]*{why}")


# Answers as TLC does on a spec that holds and on its broken setup, at once, so that every mix can be tried. A spec
# with the word Wrong fails. The real TLC judges the same files in test_proofs.py.
QUICK_TLC = """case "$*" in
  *run.cfg*) ;;
  *) exec "$REAL" "$@" ;;
esac
[ -z "$ONE_AT_A_TIME" ] || mkdir "$ONE_AT_A_TIME" || exit 1
for spec; do :; done
rule=$(sed -n 's/^INVARIANT //p' run.cfg)
sleep "${TLC_TAKES:-0}"
[ -z "$ONE_AT_A_TIME" ] || rmdir "$ONE_AT_A_TIME"
if grep -q 'AskPayment = FALSE' run.cfg || grep -q Wrong "$spec"; then echo "Error: Invariant $rule is violated."; exit 12; fi
echo 'Model checking completed. No error has been found.'
echo '20 states generated, 9 distinct states found, 0 states left on queue.'
"""


def several(count, wrong=(), cases=None):
    """The shop with as many rules as asked, each on a spec of its own."""
    files = {**documents(), **CHECK}
    rules = [f"R{n}" for n in range(1, count + 1)]
    design, plan = files["docs/ARCHITECTURE.md"], files[PLAN]
    files["docs/ARCHITECTURE.md"] = design[: design.index("| R1 |")] + "".join(
        f"| {rule} | Order {rule} ships only after it is paid. | TLA+ |\n" for rule in rules)
    files[PLAN] = plan[: plan.index("| [ ] | 1 |")] + "".join(
        f"| [x] | {n} | Ship {rule} | - | {rule} | unit tests | the check passes |\n" for n, rule in enumerate(rules, 1))
    for rule in rules:
        spec = (STARTER / "tla/Order.tla").read_text().replace("MODULE Order", f"MODULE Order{rule}").replace("R2", rule)
        files[f"proofs/tla/Order{rule}.tla"] = spec.replace("An example", "Wrong") if rule in wrong else spec
        for config in ("cfg", "broken.cfg"):
            text = (STARTER / f"tla/R2.{config}").read_text()
            files[f"proofs/tla/{rule}.{config}"] = text.replace("Order.tla", f"Order{rule}.tla").replace("R2", rule)
        files[f"proofs/cases/{rule}.sh"] = (cases or {}).get(rule, "exit 0\n")
    return files


@contextlib.contextmanager
def computer(files, processors=8, gigabytes=32, **env):
    """A project on a made-up computer of this size, with the quick TLC."""
    with tools() as folder, Project(files) as project:
        stub(folder / "stub", "getconf", f"echo {processors}\n")
        stub(folder / "stub", "sysctl", f"echo {gigabytes * 2**30}\n")
        path = stub(folder / "stub", "java", QUICK_TLC)
        yield project, environment(folder, **{"PATH": path, "ONE_AT_A_TIME": "", **env}), folder


def runs(program):
    try:
        os.kill(program, 0)
    except ProcessLookupError:
        return False
    return True


def within(seconds, happens):
    until = time.monotonic() + seconds
    while not happens():
        if time.monotonic() > until:
            return False
        time.sleep(0.1)
    return True


class SeveralAtOnce(unittest.TestCase):
    def test_one_that_fails_refuses_whatever_the_others_do(self):
        """Rule: the check passes only when every rule asked for passed, in whatever order they end.

        Bounded: three rules checked at once, each one passing, with a wrong proof, with cases that fail and with
        cases that are killed. The orders in which they end take turns."""
        ends = ("passes", "proof", "cases", "killed")
        orders = list(itertools.permutations((0, 0.4, 0.8)))
        mixes = list(itertools.product(ends, repeat=3))

        def run(numbered):
            number, mix = numbered
            rules = dict(zip(("R1", "R2", "R3"), mix))
            last = {"passes": "exit 0", "proof": "exit 0", "cases": "echo shipped unpaid; exit 1", "killed": "kill -9 $$"}
            cases = {rule: f"sleep {takes}\n{last[end]}\n" for (rule, end), takes in zip(rules.items(), orders[number % 6])}
            with computer(several(3, [rule for rule, end in rules.items() if end == "proof"], cases)) as (project, env, _):
                return check(project.path, env)

        with concurrent.futures.ThreadPoolExecutor(6) as pool:
            for mix, (code, said) in zip(mixes, pool.map(run, enumerate(mixes))):
                with self.subTest(mix=mix):
                    self.assertEqual({rule: line.split()[0] for rule, line in lines(said).items()},
                                     {f"R{n}": "ok" if end == "passes" else "REFUSED" for n, end in enumerate(mix, 1)}, said)
                    self.assertEqual(code, 0 if set(mix) == {"passes"} else 1, said)
                    self.assertEqual("every proof asked for holds" in said, code == 0, said)
        self.assertEqual(len(mixes), 64)

    def test_a_refused_push(self):
        """Intent: one failing rule among several at once still refuses the push."""
        hook = "#!/bin/sh\nunset $(git rev-parse --local-env-vars)\nexec sh scripts/proofs.sh >&2\n"
        with computer(several(4, cases={"R3": "echo shipped unpaid; exit 1\n"})) as (project, env, folder):
            project.git("init", "-q", "--bare", str(folder / "origin"))
            (project.path / ".git/hooks/pre-push").write_text(hook)
            (project.path / ".git/hooks/pre-push").chmod(0o755)
            push = ["git", "push", "-q", str(folder / "origin"), "main"]
            for repaired in (False, True):
                if repaired:
                    project.commit({"proofs/cases/R3.sh": "exit 0\n"})
                done = subprocess.run(push, cwd=project.path, env=env, capture_output=True, text=True)
                arrived = subprocess.run(["git", "rev-parse", "main"], cwd=folder / "origin", capture_output=True).returncode == 0
                self.assertEqual((done.returncode == 0, arrived), (repaired, repaired), done.stderr)
                self.assertEqual("REFUSED  R3" in done.stderr, not repaired, done.stderr)

    def test_as_many_at_once_as_the_computer_allows(self):
        """Intent: rules run on all processors. Two take two parts at once, one takes one, and half of 8 GB holds one TLC."""
        # Each waits for the other for up to 30 seconds, so they pass only when they run together.
        meet = ('echo >"$MEET/$$"\ntries=0\nuntil [ "$(ls "$MEET" | wc -l)" -ge 2 ]; do\n'
                '  tries=$((tries + 1)); [ "$tries" -lt 300 ] || { echo alone; exit 1; }; sleep 0.1\ndone\n')
        with tempfile.TemporaryDirectory() as place:
            with computer(several(2, cases={"R1": meet, "R2": meet}), processors=2, MEET=place) as (project, env, _):
                code, said = check(project.path, env)
                self.assertEqual(code, 0, said)
        alone = 'mkdir "$CASES_LOG.lock" || exit 1\nsleep 0.3\nrmdir "$CASES_LOG.lock"\n'
        with computer(several(4, cases={f"R{n}": alone for n in range(1, 5)}), processors=1) as (project, env, _):
            code, said = check(project.path, env)
            self.assertEqual(code, 0, said)
        with computer(several(4), gigabytes=8, TLC_TAKES="0.3") as (project, env, folder):
            code, said = check(project.path, {**env, "ONE_AT_A_TIME": str(folder / "tlc")})
            self.assertEqual(code, 0, said)

    def test_the_longest_starts_first(self):
        """By the last run's seconds, on a computer that runs one part at a time."""
        takes = {"R1": 0, "R2": 1.2, "R3": 2.4}
        cases = {rule: f'echo {rule} >>"$CASES_LOG"\nsleep {seconds}\n' for rule, seconds in takes.items()}
        with computer(several(3, cases=cases), processors=1) as (project, env, folder):
            for _ in range(2):
                (folder / "cases.log").unlink(missing_ok=True)
                code, said = check(project.path, env)
                self.assertEqual(code, 0, said)
            self.assertEqual((folder / "cases.log").read_text().split(), ["R3", "R2", "R1"])
        self.assertIn("Proofs run: 0, reused: 3.", said)

    def test_a_part_that_cannot_write_its_end_does_not_hang_the_check(self):
        """As in a full temporary folder: the file for the cases' seconds takes no words."""
        with tempfile.TemporaryDirectory() as temp:
            close = 'cd "$TMPDIR"/proofs.*/R1 && : >>cases.took && chmod 444 cases.took\n'
            with computer(several(2, cases={"R1": close}), TMPDIR=temp) as (project, env, _):
                done = subprocess.run(["sh", "scripts/proofs.sh"], cwd=project.path, env=env, capture_output=True, text=True, timeout=240)
        self.assertEqual(sorted(lines(done.stdout)), ["R1", "R2"], done.stdout + done.stderr)

    def test_a_part_that_is_killed_stops_the_check(self):
        """As when a computer out of memory ends it: the part never says that it ended."""
        # Claude Code's sandbox refuses ps on a Mac, and lsof says the same there.
        kill = 'above=$(ps -o ppid= -p $PPID || lsof -a -p $PPID -d cwd -F R | sed -n s/^R//p)\nkill -9 $above\n'
        with computer(several(2, cases={"R1": kill})) as (project, env, _):
            done = subprocess.run(["sh", "scripts/proofs.sh"], cwd=project.path, env=env, capture_output=True, text=True, timeout=240)
        self.assertEqual(done.returncode, 2, done.stdout + done.stderr)
        self.assertIn("a part of R1's check was stopped before it ended", done.stderr)

    def test_a_stopped_check_leaves_nothing_running(self):
        with tempfile.TemporaryDirectory() as temp:
            wait = 'echo $$ >"$CASES_LOG.$$"\nsleep 60\n'
            with computer(several(2, cases={"R1": wait, "R2": wait}), TMPDIR=temp) as (project, env, folder):
                started = subprocess.Popen(["sh", "scripts/proofs.sh"], cwd=project.path, env=env,
                                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                # A file is there for a moment before its number is.
                numbers = lambda: [text for p in folder.glob("cases.log.*") if (text := p.read_text().strip())]
                self.assertTrue(within(60, lambda: len(numbers()) == 2))
                programs = [int(text) for text in numbers()]
                started.send_signal(signal.SIGTERM)
                self.assertEqual(started.wait(20), 2)
                # They sleep for 60 seconds, so in 20 none ends by itself.
                self.assertTrue(within(20, lambda: not any(map(runs, programs))))
            self.assertEqual(os.listdir(temp), [])


# What the two cases start: a program in a session of its own, and two that start others all the time, one of which takes
# no signal. Each program ends by itself after half a minute, and these two start no more than 60 each.
FORKS = "for _ in $(seq 60); do sleep 30 & sleep 0.05; done\nwait\n"
FAMILY = {
    "R1": "python3 -c 'import os, time; os.setsid(); time.sleep(30)' &\necho >\"$CASES_LOG.R1\"\n" + FORKS,
    "R2": "trap '' HUP INT TERM\necho >\"$CASES_LOG.R2\"\n" + FORKS,
}
# A signal that a shell had the tests ignore would be ignored by the check too.
TAKES_SIGNALS = """import os, signal, sys
for number in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
    signal.signal(number, signal.SIG_DFL)
os.execvp(sys.argv[1], sys.argv[1:])
"""


class TheStop(unittest.TestCase):
    """Rule: once a stopped check has ended, none of the programs it started is running.

    Bounded: each signal that stops it, when the first case runs and when both do, and each where ps works and
    where it is refused, as in Claude Code's sandbox on a Mac. A second signal follows each time. In that
    sandbox a stopped check once left its cases and TLC running, and these tests only ran where ps works."""

    def stop(self, number, cases, refused):
        """How the check ended, whether a program still ran then, and what was left in the temporary folder."""
        with tempfile.TemporaryDirectory() as temp, computer(several(2, cases=FAMILY), TMPDIR=temp) as (project, env, folder):
            # Slow, as on a busy computer, so that programs start others between the look and the signal.
            stub(folder / "stub", "ps", "exit 126\n" if refused else '"$REAL" "$@" || exit\nsleep 0.1\n')
            # Each program the check starts gets this end of the pipe, so the other end closes when the last has ended.
            read, write = os.pipe()
            try:
                started = subprocess.Popen(
                    [sys.executable, "-c", TAKES_SIGNALS, "sh", "scripts/proofs.sh"], cwd=project.path, env=env,
                    pass_fds=[write], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                os.close(write)
                self.assertTrue(within(60, lambda: len(list(folder.glob("cases.log.*"))) >= cases), "the cases did not start")
                started.send_signal(number)
                time.sleep(0.3)
                started.send_signal(number)
                code = started.wait(60)
                return code, not select.select([read], [], [], 0)[0], os.listdir(temp)
            finally:
                os.close(read)

    def test_no_stop_leaves_a_program(self):
        stops = list(itertools.product((signal.SIGHUP, signal.SIGINT, signal.SIGTERM), (1, 2), (False, True)))
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            for stop, ended in zip(stops, pool.map(lambda stop: self.stop(*stop), stops)):
                with self.subTest(signal=stop[0].name, cases=stop[1], ps_refused=stop[2]):
                    self.assertEqual(ended, (2, False, []))
        self.assertEqual(len(stops), 12)


if __name__ == "__main__":
    unittest.main()
