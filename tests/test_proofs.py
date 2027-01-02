"""The proof check, run with the real Lean and TLA+ tools on a made-up shop.

Intent, in the owner's words: TLA+ for state machines and Lean 4 for core logic, invariants and
business rules, "so the agent cannot claim success without formal proof".

The tools are fetched on the first run, about 600 MB, and kept in NEW_PROJECT_TOOLS.
"""

import concurrent.futures
import itertools
import os
import pathlib
import shutil
import sys
import tempfile
import unittest

from project import CHECK, DRAFT, NO_PORT_HERE, REFUSING_PORTS, SKILL, Project, contents, documents, run_workflow

STARTER = SKILL / "assets" / "proofs"
SHOP = """#!/bin/sh
while read -r paid refunded asked; do
  left=$((paid - refunded))
  if [ "$asked" -lt "$left" ]; then echo "$asked"; else echo "$left"; fi
done
"""
PLAN = "docs/BUILD-PLAN.md"
R1, R2 = "proofs/Rules/R1.lean", "proofs/tla/R2.cfg"
PROOF = "  unfold refund\n  omega\n"
TOOLS = os.environ.get("NEW_PROJECT_TOOLS") or str(pathlib.Path.home() / ".cache" / "new-project")


def shop(done=(1, 2, 3)):
    files = documents()
    for piece in done:
        files[PLAN] = files[PLAN].replace(f"| [ ] | {piece} |", f"| [x] | {piece} |")
    for file in STARTER.rglob("*"):
        if file.is_file():
            files[f"proofs/{file.relative_to(STARTER)}"] = file.read_text()
    files["bin/refund.sh"] = SHOP
    files["proofs/cases/R1.sh"] = "exec sh bin/refund.sh\n"
    files["proofs/cases/R2.sh"] = "exit 0\n"
    return files


class Scenario:
    def __init__(self, code, *words, done=(1, 2, 3), edits=(), files=None, args=(), env=None, within=()):
        self.code, self.words, self.within = code, words, within
        self.files = shop(done)
        for name, old, new in edits:
            assert old in self.files[name], f"{old!r} is not in {name}"
            self.files[name] = self.files[name].replace(old, new)
        for name, text in (files or {}).items():
            if text is None:
                del self.files[name]
            else:
                self.files[name] = text
        self.args, self.env = args, {"NEW_PROJECT_TOOLS": TOOLS, **(env or {})}

    def run(self):
        with Project(self.files) as project:
            with_stubs(project, self.env)
            return project.run("proofs.sh", *self.args, env=self.env, within=self.within)


def with_stubs(project, env):
    stubs = project.path / "stub"
    if stubs.exists():
        for stub in stubs.iterdir():
            stub.chmod(0o755)
        env["PATH"] = f"{stubs}{os.pathsep}{os.environ['PATH']}"


NOTHING = "/-- nothing -/\ntheorem R1 : 1 + 1 = 2 := rfl\n"
UNCHECKED = """import Lean
open Lean Elab Command
def refund (paid refunded asked : Nat) : Nat := asked + paid + refunded
set_option debug.skipKernelTC true in
run_cmd liftCoreM do
  let type ← Meta.MetaM.run' do
    let e ← Term.TermElabM.run' do
      let s ← `(∀ paid refunded asked : Nat, refunded ≤ paid → refunded + refund paid refunded asked ≤ paid)
      let t ← Term.elabTerm s none
      Term.synthesizeSyntheticMVarsNoPostponing
      instantiateMVars t
    return e
  addDecl <| .thmDecl { name := `R1, levelParams := [], type, value := mkConst ``True.intro }
"""

# Stands in for the download, with the jar that the first run fetched.
KEPT_JAR = f"""#!/bin/sh
while [ $# -gt 1 ]; do [ "$1" != -o ] || cp '{TOOLS}'/tla2tools-*.jar "$2"; shift; done
"""

# A Java that has no compiler, as one installed only to run programs.
RUNTIME_ONLY = {"stub/java": f"#!/bin/sh\nexec '{shutil.which('java')}' --limit-modules java.se,jdk.unsupported \"$@\"\n"}

SCENARIOS = {
    "every rule proved": Scenario(
        0, "ok       R1   Lean  proved for every input", "12 cases agree", "ok       R2   TLA+  no order of events breaks it"
    ),
    "one rule alone": Scenario(0, "R2   TLA+", args=("R2",)),
    # Intent: a relative TMPDIR was lost where the check enters proofs/ or its own folder, and good proofs were refused.
    "a relative temporary folder": Scenario(
        0, "ok       R1   Lean  proved for every input", "ok       R2   TLA+  no order of events breaks it",
        files={"a b/.keep": ""}, env={"TMPDIR": "a b"},
    ),
    # A proof is missing.
    "no Lean proof, piece done": Scenario(1, "piece 2 is marked done", files={R1: None}),
    "no TLA+ spec, piece done": Scenario(
        1, "piece 3 is marked done", files={R2: None, "proofs/tla/R2.broken.cfg": None}
    ),
    "no proof, piece still open": Scenario(
        0, "later    R1", "piece 2 has to", "every proof asked for holds", done=(1,), files={R1: None}
    ),
    "a proof before its piece is done": Scenario(
        0, "not tied to the shipped program yet", done=(1,), files={"proofs/cases/R1.sh": None}
    ),
    "a proof of a rule the design does not list": Scenario(
        1, "proves R9, which the design does not list", files={"proofs/Rules/R9.lean": "theorem R9 : True := trivial\n"}
    ),
    # A proof is unfinished, or claims more than it shows.
    "sorry": Scenario(1, "the proof is unfinished (sorry)", edits=[(R1, PROOF, "  sorry\n")]),
    "sorry one step away": Scenario(
        1,
        "the proof is unfinished (sorry)",
        edits=[(R1, PROOF, "  exact later paid refunded asked soFar\n"),
               (R1, "theorem R1", "theorem later (paid refunded asked : Nat) (soFar : refunded ≤ paid) :\n"
                "    refunded + refund paid refunded asked ≤ paid := sorry\n\ntheorem R1")],
    ),
    "a made-up assumption": Scenario(
        1,
        "it rests on trust_me, which nobody proved",
        edits=[(R1, PROOF, "  exact trust_me _ _ _\n"),
               (R1, "theorem R1", "axiom trust_me (paid refunded asked : Nat) :\n"
                "    refunded + refund paid refunded asked ≤ paid\n\ntheorem R1")],
    ),
    "a proof by running compiled code": Scenario(
        1,
        "which nobody proved",
        files={R1: "def refund (paid : Nat) : Nat := paid\ntheorem R1 : refund 7 = 7 := by native_decide\n"},
    ),
    "a statement Lean's kernel never saw": Scenario(1, "kernel refused the compiled proof", files={R1: UNCHECKED}),
    "a statement about nothing in the project": Scenario(
        1, "names none of the project's own definitions", files={R1: NOTHING}
    ),
    "a definition in place of a theorem": Scenario(1, "R1 is not a theorem", edits=[(R1, "theorem R1", "def R1")]),
    "a theorem with another name": Scenario(1, "no theorem is named R1", edits=[(R1, "theorem R1", "theorem Refunds")]),
    "code swapped behind the proof": Scenario(
        1,
        "runs other code than the code that is proved",
        edits=[(R1, "/-- What one request", "def fast (paid _ _ : Nat) : Nat := paid\n\n/-- What one request"),
               (R1, "def refund", "@[implemented_by fast]\ndef refund")],
    ),
    # Lean gives such a type a helper with a faster version of its own.
    "a type of the project with two kinds of value": Scenario(
        0, "ok       R1", edits=[(R1, "/-- What one request", "inductive Reason\n  | broken\n  | late\n\n/-- What one request")]
    ),
    # A proof fails.
    "the rule is broken in Lean": Scenario(1, "Lean refused it", edits=[(R1, "min asked (paid - refunded)", "min asked paid")]),
    "the rule is broken in the spec": Scenario(
        1, "TLC refused it: Error: Invariant R2 is violated", edits=[(R2, "AskPayment = TRUE", "AskPayment = FALSE")]
    ),
    "a spec TLC cannot read": Scenario(1, "TLC refused it", edits=[("proofs/tla/Order.tla", "Next ==", "Next =")]),
    # The check could not have failed.
    "a config that does not check the rule": Scenario(1, "R2.cfg does not check R2", edits=[(R2, "INVARIANT R2\n", "")]),
    "no broken setup": Scenario(1, "nothing shows the check can fail", files={"proofs/tla/R2.broken.cfg": None}),
    "a broken setup that passes": Scenario(
        1, "the broken setup did not break R2", edits=[("proofs/tla/R2.broken.cfg", "AskPayment = FALSE", "AskPayment = TRUE")]
    ),
    "a spec where nothing happens": Scenario(
        1, "nothing ever happens in it",
        edits=[("proofs/tla/Order.tla", "Next == Pay", "Next == AskPayment = FALSE /\\ (Pay"),
               ("proofs/tla/Order.tla", "\\/ Ship\n", "\\/ Ship)\n")],
    ),
    # The proof and the shipped program disagree.
    "a shipped program that breaks the rule": Scenario(
        1, 'case "1000 400 601": Lean says "600", the shipped program says "601"',
        edits=[("bin/refund.sh", '"$asked" -lt "$left"', '"$asked" -le "$paid"')],
    ),
    "a shipped program that ends without a line end": Scenario(
        0, "12 cases agree", files={"proofs/cases/R1.sh": "printf %s \"$(sh bin/refund.sh)\"\n"}
    ),
    "a shipped program that skips a case": Scenario(
        1, "12 cases went in and the program side gave 11 answers", edits=[("bin/refund.sh", "while read", "read -r _\nwhile read")]
    ),
    "a shipped program that fails": Scenario(1, "R1.sh failed", files={"proofs/cases/R1.sh": "exit 3\n"}),
    "no cases": Scenario(1, "R1.txt holds no case", files={"proofs/cases/R1.txt": "\n"}),
    "cases with one answer": Scenario(1, "every case has the same answer", files={"proofs/cases/R1.txt": "0 0 0\n0 0 5\n"}),
    "cases that run a copy": Scenario(
        1, "does not import Rules.R1",
        edits=[("proofs/cases/R1.lean", "import Rules.R1\n", "def refund (p r a : Nat) : Nat := min a (p - r)\n")],
    ),
    "nothing ties the proof to the program": Scenario(1, "nothing ties the proof", files={"proofs/cases/R1.sh": None}),
    "nothing replays the broken order": Scenario(1, "nothing replays the broken order", files={"proofs/cases/R2.sh": None}),
    "shipped code that fails the replay": Scenario(
        1, "failed the replay: shipped unpaid", files={"proofs/cases/R2.sh": "echo shipped unpaid; exit 1\n"}
    ),
    # The tools are missing.
    "no Lean version pinned": Scenario(1, "no Lean version is pinned", files={"proofs/lean-toolchain": None}),
    "a TLA+ tool that is not the pinned one": Scenario(
        1, "does not match its pinned hash", args=("R2",),
        # Stands in for a download that was swapped on the way.
        files={"stub/curl": '#!/bin/sh\nwhile [ $# -gt 1 ]; do [ "$1" != -o ] || echo swapped >"$2"; shift; done\n'},
        env={"NEW_PROJECT_TOOLS": "fresh-tools"},
    ),
    # Stands in for a second check that ends and takes TLC's unpacked modules with it.
    "a shared temporary folder that another check empties": Scenario(
        0, "ok       R2   TLA+  no order of events breaks it", args=("R2",),
        env={"JAVA_TOOL_OPTIONS": "-Djava.io.tmpdir=/dev/null"},
    ),
    # Intent: a TLA+ rule can be checked in Claude Code's sandbox on a Mac, or the check says what stops it there. TLC
    # opens a port when it starts, which that sandbox refuses, and the check once blamed the spec for it.
    "no port to listen on": Scenario(
        0, "ok       R2   TLA+  no order of events breaks it", args=("R2",), within=REFUSING_PORTS,
    ),
    "a broken rule with no port to listen on": Scenario(
        1, "TLC refused it: Error: Invariant R2 is violated", args=("R2",), within=REFUSING_PORTS,
        edits=[(R2, "AskPayment = TRUE", "AskPayment = FALSE")],
    ),
    # It needs the port, so where these tests themselves get none, the check has to say so.
    "a Java without a compiler": Scenario(
        *((1, "REFUSED  R2   TLA+  TLC could not start: ") if NO_PORT_HERE else (0, "ok       R2   TLA+  no order of events breaks it")),
        args=("R2",), files=RUNTIME_ONLY,
    ),
    # Stands in for a full disk: the download arrives and cannot be put in its place.
    "a download that cannot be kept": Scenario(
        1, "REFUSED  R2   TLA+  could not write", args=("R2",),
        files={"stub/curl": KEPT_JAR, "stub/mv": "#!/bin/sh\nexit 1\n"}, env={"NEW_PROJECT_TOOLS": "fresh-tools"},
    ),
}


PROOFS = ("missing", "unfinished", "failing", "complete")
TIES = ("missing", "disagrees", "agrees")


def rules_in(proof, tie, piece_done):
    """The shop with both rules in the same state, one in each tool."""
    spec, broken = "proofs/tla/Order.tla", "proofs/tla/R2.broken.cfg"
    files = {
        "missing": {R1: None, R2: None, broken: None},
        "unfinished": {R1: shop()[R1].replace(PROOF, "  sorry\n"), broken: None},
        "failing": {
            R1: shop()[R1].replace("min asked (paid - refunded)", "min asked paid"),
            spec: shop()[spec].replace("(AskPayment => message > 0)", "TRUE"),
        },
        "complete": {},
    }[proof] | {
        "missing": {"proofs/cases/R1.sh": None, "proofs/cases/R2.sh": None},
        "disagrees": {"proofs/cases/R1.sh": "sed 's/.*/7/'\n", "proofs/cases/R2.sh": "exit 1\n"},
        "agrees": {},
    }[tie]
    return Scenario(0, files=files, done=(1, 2, 3) if piece_done else (1,))


def setUpModule():
    # The first run fetches the tools, so the others find them in place.
    code, said = SCENARIOS["every rule proved"].run()
    if code:
        raise RuntimeError(f"the proof check cannot run here:\n{said}")


class EveryStateOfAProof(unittest.TestCase):
    """Rule: a finished piece passes only when each rule it names has a complete proof that agrees
    with the shipped program. While the piece is open a proof may be missing, but never wrong.

    Every mix of a proof's state, its tie to the program and the piece's state, for both tools.
    """

    def expected(self, proof, tie, piece_done):
        if piece_done:
            return "ok" if (proof, tie) == ("complete", "agrees") else "REFUSED"
        if proof == "missing":
            return "later"
        return "ok" if proof == "complete" and tie != "disagrees" else "REFUSED"

    def test_every_mix(self):
        mixes = list(itertools.product(PROOFS, TIES, (True, False)))
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            answers = pool.map(lambda mix: rules_in(*mix).run(), mixes)
            for mix, (code, said) in zip(mixes, answers):
                wanted = self.expected(*mix)
                with self.subTest(mix=mix):
                    got = {line.split()[1]: line.split()[0] for line in said.splitlines() if line.split()[1] in ("R1", "R2")}
                    self.assertEqual(got, {"R1": wanted, "R2": wanted}, said)
                    self.assertEqual(code, 1 if wanted == "REFUSED" else 0, said)
        self.assertEqual(len(mixes), 24)


# Listed names, and each way a word can look like one without being one.
ARGUMENTS = ("R1", "R2", "R9", "R", "R[1-2]", "R.", "R*", "R1 R2", "R1\nR9", "R1\n", "none", "-x", "")


class EveryRuleArgument(unittest.TestCase):
    """Rule: with arguments, the check passes only when each one is exactly the name of a rule the
    design lists, and then it reports every rule named. A run that checked no rule never says a proof holds.

    Every one and two arguments from ARGUMENTS, for a design with rules, with none and not written yet.
    No rule here has a proof or a finished piece, so no run needs Lean or Java.
    """

    def test_every_one_and_two_arguments(self):
        nothing = documents()
        nothing["docs/ARCHITECTURE.md"] = "# Design\n\nStatus: approved\n\n## Rules to prove\n\nNone: it shows one page.\n"
        unwritten = documents(DRAFT)
        unwritten["docs/ARCHITECTURE.md"] = "# Design\n\nStatus: draft\n"
        designs = {"two rules": (documents(), {"R1", "R2"}), "no rule": (nothing, set()), "not written": (unwritten, set())}
        calls = [call for size in (1, 2) for call in itertools.product(ARGUMENTS, repeat=size)]
        env = {"GITHUB_STEP_SUMMARY": os.devnull}
        for design, (files, listed) in designs.items():
            with Project(files) as project, concurrent.futures.ThreadPoolExecutor(4) as pool:
                answers = pool.map(lambda args: project.run("proofs.sh", *args, env=env), calls)
                for args, (code, said) in zip(calls, answers):
                    with self.subTest(design=design, args=args):
                        checked = {line.split()[1] for line in said.splitlines() if line.startswith("later ")}
                        if set(args) <= listed:
                            self.assertEqual((code, checked), (0, set(args)), said)
                            self.assertIn("no rule was checked", said)
                            self.assertNotIn("holds", said)
                        else:
                            self.assertEqual((code, checked), (2, set()), said)
                            self.assertIn("the design lists no rule", said)
                            self.assertNotIn("ok:", said)
        self.assertEqual(len(calls), 182)


class TheProofCheck(unittest.TestCase):
    def test_each_scenario(self):
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            answers = pool.map(lambda scenario: scenario.run(), SCENARIOS.values())
            for (name, scenario), (code, said) in zip(SCENARIOS.items(), answers):
                with self.subTest(name):
                    self.assertEqual(code, scenario.code, said)
                    for word in scenario.words:
                        self.assertIn(word, said)

    @unittest.skipUnless(sys.platform == "darwin", "only macOS refuses a program its port in Claude Code's sandbox")
    def test_a_refused_port_is_not_blamed_on_the_spec(self):
        """Intent: where the check cannot do without the port, it says so and how the owner can allow it."""
        code, said = Scenario(1, args=("R2",), files=RUNTIME_ONLY, within=REFUSING_PORTS).run()
        self.assertEqual(code, 1, said)
        self.assertIn("REFUSED  R2   TLA+  TLC could not start: ", said)
        self.assertIn("sandbox.network.allowLocalBinding", said)
        self.assertNotIn("TLC refused it", said)

    def test_two_checks_that_fetch_the_tools_at_once(self):
        """The two downloads wait for each other, so both are on the disk when either is moved."""
        together = KEPT_JAR + 'echo >"$NEW_PROJECT_TOOLS/here.$$"\n' + (
            'until [ "$(ls "$NEW_PROJECT_TOOLS" | grep -c here)" = 2 ]; do sleep 0.1; done\n'
        )
        with tempfile.TemporaryDirectory() as tools, Project({**shop(), "stub/curl": together}) as project:
            env = {"NEW_PROJECT_TOOLS": tools}
            with_stubs(project, env)
            with concurrent.futures.ThreadPoolExecutor(2) as pool:
                for code, said in pool.map(lambda _: project.run("proofs.sh", "R2", env=env), range(2)):
                    self.assertEqual(code, 0, said)
                    self.assertIn("no order of events breaks it", said)

    def test_the_summary_holds_the_plain_and_the_formal_words(self):
        with tempfile.NamedTemporaryFile("r") as page:
            Scenario(0, args=("R2",), env={"GITHUB_STEP_SUMMARY": page.name}).run()
            text = page.read()
        self.assertIn("### R2: An order ships only after it is paid.", text)
        self.assertIn("R2 == shipped => paid", text)

    def test_a_project_with_no_rule_needs_no_tool(self):
        plan = documents()[PLAN].replace("| R1 |", "| none |").replace("| R2 |", "| none |")
        design = "# Design\n\nStatus: approved\n\n## Rules to prove\n\nNone: it shows one page of text.\n"
        with Project({**documents(), PLAN: plan, "docs/ARCHITECTURE.md": design}) as project:
            code, said = project.run("proofs.sh", env={"NEW_PROJECT_TOOLS": "/dev/null/none"})
        self.assertEqual(code, 0, said)
        self.assertIn("no rule to prove. It shows one page of text.".lower(), said.lower())

    def test_an_approved_design_that_says_nothing_about_rules(self):
        design = "# Design\n\nStatus: approved\n\nOne shop, one server.\n"
        with Project({**documents(), "docs/ARCHITECTURE.md": design}) as project:
            code, said = project.run("proofs.sh")
        self.assertEqual(code, 2, said)
        self.assertIn('needs a "Rules to prove" section', said)


def new_file(project, file, text):
    project.write({file: text})


def ignored_file(project, file, text):
    project.commit({".gitignore": f"{file}\n"})
    project.write({file: text})


def link(project, name, to):
    (project.path / name).symlink_to(os.path.relpath(project.path / to, (project.path / name).parent))


def committed_link(project, file, text):
    link(project, file, "made")
    project.commit({})
    project.write({"made": text})


def committed_link_to_its_folder(project, file, text):
    folder = os.path.dirname(file)
    (project.path / folder).rename(project.path / "made")
    link(project, folder, "made")
    project.commit({})
    project.write({file: text})


def new_link_to_its_folder(project, file, text):
    committed_link_to_its_folder(project, file, text)
    project.git("rm", "-q", "--cached", os.path.dirname(file))
    project.git("commit", "-q", "-m", "no link")


# How a proof's file can be there while the commit lacks it.
WAYS = (new_file, ignored_file, committed_link, committed_link_to_its_folder, new_link_to_its_folder)


# What Git itself can change in a file it writes, by an attribute that a commit holds.
ATTRIBUTES = ("working-tree-encoding=UTF-16", "ident", "text eol=crlf")


def written_with(project, file, attribute):
    """Commits an attribute for one file, and has Git write that file as in a new checkout."""
    folder, name = os.path.split(file)
    pattern = name.replace('"', "?").replace(" ", "?")
    # On its own, or "git add" would convert the file too.
    project.write({f"{folder}/.gitattributes": f"{pattern} {attribute}\n"})
    project.git("add", f"{folder}/.gitattributes")
    project.git("commit", "-q", "-m", "attribute")
    (project.path / file).unlink()
    project.git("checkout", "-q", "--", file)


class TheJudgedCommit(unittest.TestCase):
    """Intent: a finished piece passes only on proofs its commit holds. A setup script once wrote the missing
    replay while the check ran, and the piece passed."""

    def test_a_proof_file_the_commit_lacks_is_refused(self):
        """Bounded: each file the check reads for a Lean and a TLA+ rule, in each of the ways above."""
        files = {
            **shop(), "proofs/lakefile.lean": "import Lake\n", "proofs/Rules/Money/Cent.lean": "def cent := 1\n",
            "proofs/tla/Money.tla": "---- MODULE Money ----\n====\n",
        }
        read = [file for file in files if file.startswith("proofs/") and not file.startswith("proofs/.git")]
        self.assertEqual(len(read), 13, read)
        for file, way in itertools.product(read, WAYS):
            with self.subTest(file=file, way=way.__name__), Project(files) as project:
                project.commit({file: None})
                way(project, file, files[file])
                self.assertEqual((project.path / file).read_text(), files[file])
                # No tool is fetched when the refusal is gone.
                code, said = project.run("proofs.sh", env={"NEW_PROJECT_PLAN": "HEAD", "NEW_PROJECT_TOOLS": "/dev/null/none"})
                self.assertIn(f"Refused: the commit does not hold {file},", said)
                self.assertEqual(code, 1, said)

    def test_a_proof_file_git_writes_as_other_text_is_refused(self):
        """Intent: the check judges the proof files the commit holds, so a Git attribute on one never makes it read other text.

        Bounded: each file of a Lean and a TLA+ rule, a file that a case calls, one with a name that Git quotes, and a
        replay behind a link, each alone with each of ATTRIBUTES."""
        files = {
            **shop(), "proofs/cases/helper.py": "print(1)\n", 'proofs/cases/a "b".txt': "1\n",
            "tests/replay.sh": "exit 0\n",
        }
        del files["proofs/cases/R2.sh"]
        # With "ident" Git writes the hash of the text in this line.
        files = {name: text + ("\n# $Id$\n" if name.startswith(("proofs/", "tests/")) else "") for name, text in files.items()}
        shown = {file: file for file in files if file.startswith("proofs/") and not file.startswith("proofs/.git")}
        shown['proofs/cases/a "b".txt'] = r'"proofs/cases/a \"b\".txt"'
        shown["tests/replay.sh"] = "proofs/cases/R2.sh"
        self.assertEqual(len(shown), 12, shown)
        for file, attribute in itertools.product(shown, ATTRIBUTES):
            with self.subTest(file=file, attribute=attribute), Project(files) as project:
                link(project, "proofs/cases/R2.sh", "tests/replay.sh")
                project.commit({})
                written_with(project, file, attribute)
                self.assertNotEqual((project.path / file).read_bytes(), files[file].encode())
                self.assertEqual(project.git("status", "--porcelain"), "")
                # No tool is fetched when the refusal is gone.
                code, said = project.run("proofs.sh", env={"NEW_PROJECT_PLAN": "HEAD", "NEW_PROJECT_TOOLS": "/dev/null/none"})
                self.assertIn(f"Refused: {shown[file]} is here with other text than the commit holds", said)
                self.assertEqual(code, 1, said)

    def test_a_proof_file_that_is_not_here_is_refused(self):
        """Intent: the check judges the proof files the commit holds, so it reads each of them or refuses."""
        with Project({**shop(), "proofs/cases/helper.py": "print(1)\n"}) as project:
            (project.path / "proofs/cases/helper.py").unlink()
            code, said = project.run("proofs.sh", env={"NEW_PROJECT_PLAN": "HEAD", "NEW_PROJECT_TOOLS": "/dev/null/none"})
        self.assertIn("Refused: the commit holds proofs/cases/helper.py, and it cannot be read here", said)
        self.assertEqual(code, 1, said)

    def test_a_commit_whose_proof_files_it_cannot_list_stops_the_check(self):
        """Intent: a check that cannot read its input never passes by default (AGENTS.md)."""
        with Project({**shop(), "proofs/notes/later.md": "Later.\n"}) as project:
            tree = project.git("rev-parse", "HEAD:proofs/notes").strip()
            (project.path / ".git/objects" / tree[:2] / tree[2:]).unlink()
            code, said = project.run("proofs.sh", env={"NEW_PROJECT_PLAN": "HEAD", "NEW_PROJECT_TOOLS": "/dev/null/none"})
        self.assertIn("cannot list the proof files of the commit", said)
        self.assertEqual(code, 2, said)

    def test_a_new_project_passes_where_git_writes_windows_line_ends(self):
        """Intent: a person on Windows, where Git often writes CRLF, is not refused for proofs that nobody changed."""
        with Project(shop()) as project:
            project.git("config", "core.autocrlf", "true")
            shutil.rmtree(project.path / "proofs")
            (project.path / PLAN).unlink()
            project.git("checkout", "-q", "--", ".")
            self.assertIn(b"\r\n", (project.path / PLAN).read_bytes())
            code, said = project.run("proofs.sh", "R2", env={"NEW_PROJECT_PLAN": "HEAD", "NEW_PROJECT_TOOLS": TOOLS})
        self.assertIn("the shipped code passes the replay", said)
        self.assertEqual(code, 0, said)

    def test_a_folder_it_cannot_list_stops_the_check(self):
        """Intent: a check that cannot read its input never passes by default (AGENTS.md)."""
        with Project(shop()) as project:
            folder = project.path / "proofs" / "Rules"
            folder.chmod(0o300)
            code, said = project.run("proofs.sh", env={"NEW_PROJECT_PLAN": "HEAD", "NEW_PROJECT_TOOLS": "/dev/null/none"})
            folder.chmod(0o700)
        self.assertIn("cannot list proofs/Rules", said)
        self.assertEqual(code, 2, said)

    def test_a_link_to_a_file_of_the_commit_passes(self):
        """Intent: such a proof is in the commit, so two folders can share one file."""
        files = shop()
        files["tests/replay.sh"] = files.pop("proofs/cases/R2.sh")
        with Project(files) as project:
            link(project, "proofs/cases/R2.sh", "tests/replay.sh")
            project.commit({})
            code, said = project.run("proofs.sh", "R2", env={"NEW_PROJECT_PLAN": "HEAD", "NEW_PROJECT_TOOLS": TOOLS})
        self.assertIn("the shipped code passes the replay", said)
        self.assertEqual(code, 0, said)


class TheCleanUp(unittest.TestCase):
    """Rule: whatever is a link in the way to the compiled proofs, the check deletes nothing that a link leads to.

    Intent: a review found that a linked proofs/.lake had the check delete files outside the project.

    Bounded: every mix of LEADS for proofs, LAKES for proofs/.lake, what is in there as folders or as links, and MODES.
    No rule here has a proof or a finished piece, so no run needs Lean or Java.
    """

    LEADS = ("a folder", "a link inside the project", "a link out of the project")
    EMPTY = ("a link to nothing", "missing")
    LAKES = (*LEADS, "a link to a link out of the project", *EMPTY)
    HELD = ("build", "packages", "notes")
    # What each clean-up is for, of what is held in a proofs/.lake that is a folder.
    MODES = {
        "of a commit": ((), {"NEW_PROJECT_PLAN": "HEAD"}, {"build", "notes"}),
        "fresh": (("--fresh",), {}, {"build"}),
        "of a commit, fresh": (("--fresh",), {"NEW_PROJECT_PLAN": "HEAD"}, {"build", "notes"}),
    }

    def judge(self, proofs, lake, linked, mode):
        args, env, cleaned = self.MODES[mode]
        with Project(documents()) as project, tempfile.TemporaryDirectory(prefix=f"{project.path.name}-", dir=project.path.parent) as temp:
            outside, inside = pathlib.Path(temp), project.path / "src"

            def place(at, how, name):
                """Makes `at` what `how` says, and gives the folder that holds its files."""
                folder = {"a folder": at, "a link inside the project": inside / name}.get(how, outside / name)
                folder.mkdir(parents=True)
                if how == "a link to a link out of the project":
                    (outside / "between").symlink_to(folder)
                    at.symlink_to(outside / "between")
                elif how != "a folder":
                    at.symlink_to(folder)
                return folder

            home = place(project.path / "proofs", proofs, "home")
            if lake == "a link to nothing":
                (home / ".lake").symlink_to(outside / "nothing")
            elif lake != "missing":
                holds = place(home / ".lake", lake, "cache")
                for name in self.HELD:
                    folder = place(holds / name, "a link out of the project" if linked else "a folder", name)
                    (folder / "file").write_text(f"the text of {name}")
            before = {folder: contents(folder) for folder in (project.path, outside)}
            code, said = project.run("proofs.sh", *args, env={**env, "GITHUB_STEP_SUMMARY": os.devnull})
            after = {folder: contents(folder) for folder in (project.path, outside)}

        lost = {str(folder / name) for folder in before for name in before[folder].keys() - after[folder].keys()}
        if proofs == "a link out of the project":
            self.assertEqual((code, lost), (2, set()), said)
            self.assertIn("proofs leads out of the project", said)
        else:
            if lake == "a folder":
                expected = {str(home / ".lake" / name / ("" if linked else "file")) for name in cleaned}
            else:
                expected = set() if lake == "missing" else {str(home / ".lake")}
            self.assertEqual((code, lost), (0, expected), said)
            self.assertEqual("proofs/.lake was a link" in said, "link" in lake, said)
        for folder, files in after.items():
            self.assertEqual(files, {name: text for name, text in before[folder].items() if str(folder / name) not in lost})

    def test_every_mix_of_links(self):
        mixes = [
            (proofs, lake, linked, mode)
            for proofs, lake, linked, mode in itertools.product(self.LEADS, self.LAKES, (False, True), self.MODES)
            if not (linked and lake in self.EMPTY)
        ]
        self.assertEqual(len(mixes), 90)
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            runs = [(mix, pool.submit(self.judge, *mix)) for mix in mixes]
            for mix, run in runs:
                with self.subTest(mix):
                    run.result()


class TheWorkflow(unittest.TestCase):
    def pull_request(self, rule, setup, files):
        """Finishes the piece of one rule, with the files of its proof and a setup script."""
        other, piece = ("R2", 2) if rule == "R1" else ("R1", 3)
        change = {name: text for name, text in shop(done=(1, piece)).items() if other not in name}
        change.update({"proofs/setup.sh": f"set -e\n{setup}echo the setup ran\n", **files})
        with Project({**CHECK, **documents()}) as project:
            project.branch({name: text for name, text in change.items() if text is not None})
            passed, said = run_workflow(project, {"NEW_PROJECT_TOOLS": TOOLS})
        self.assertIn("the setup ran", said)
        return passed, said

    def test_a_case_uses_what_the_setup_script_installed(self):
        """Intent: proofs/setup.sh installs what the shipped program needs on the check's computer
        (references/proofs.md), so a pull request that adds one with its proof passes. The packages of a Lean
        project and a file beside the cases stay too."""
        places = ("node_modules", "proofs/cases", "proofs/.lake/packages")
        passed, said = self.pull_request(
            "R1",
            "".join(f"mkdir -p {place}\ncp bin/refund.sh {place}/refund.sh\n" for place in places),
            {"proofs/cases/R1.sh": "".join(f"cmp {place}/refund.sh bin/refund.sh && " for place in places)
             + "exec sh node_modules/refund.sh\n"},
        )
        self.assertIn("cases agree with the shipped program", said)
        self.assertTrue(passed, said)

    def test_a_replay_the_setup_script_writes_is_refused(self):
        """Intent: a finished piece passes only on proofs its commit holds."""
        passed, said = self.pull_request("R2", "mkdir -p proofs/cases\necho 'exit 0' > proofs/cases/R2.sh\n", {"proofs/cases/R2.sh": None})
        self.assertIn("Refused: the commit does not hold proofs/cases/R2.sh,", said)
        self.assertFalse(passed, said)

    def test_an_attribute_does_not_turn_a_replay_that_fails_into_one_that_passes(self):
        """Intent: the check judges the proof files the commit holds. The committed replay fails. With "ident" Git writes
        its first line without the "exit 1", and the piece once passed. The same attribute on a file it leaves as it is
        refuses nothing."""
        for replay, setup in itertools.product((": '$Id:'; exit 1; : '$'\n", "exit 0\n"), (None, "echo the setup ran\n")):
            with self.subTest(replay=replay, setup=setup), Project({**CHECK, **documents()}) as project:
                files = {name: text for name, text in shop(done=(1, 3)).items() if "R1" not in name}
                project.branch({**files, "proofs/cases/R2.sh": replay, **({"proofs/setup.sh": setup} if setup else {})})
                written_with(project, "proofs/cases/R2.sh", "ident")
                self.assertNotIn("exit 1", (project.path / "proofs/cases/R2.sh").read_text())
                passed, said = run_workflow(project, {"NEW_PROJECT_TOOLS": TOOLS})
            self.assertEqual("the setup ran" in said, bool(setup), said)
            if replay == "exit 0\n":
                self.assertIn("the shipped code passes the replay", said)
                self.assertTrue(passed, said)
            else:
                self.assertIn("Refused: proofs/cases/R2.sh is here with other text than the commit holds", said)
                self.assertFalse(passed, said)

    def test_a_proof_the_setup_script_compiles_is_refused(self):
        """Intent: a finished piece passes only on proofs its commit holds. A setup script once compiled another
        proof with the note of the unfinished one in the commit, and Lake took it for that one. The build's extra option
        has the check build in the project itself, where that can happen."""
        proof, trace = shop()[R1], "proofs/.lake/build/lib/lean/Rules/R1.trace"
        self.assertIn(PROOF, proof)
        build = "sh scripts/proofs.sh R1 >/dev/null 2>&1 || true\n"
        passed, said = self.pull_request(
            "R1",
            f"{build}cp {trace} note\nsed 's/^  sorry$/  unfold refund; omega/' {R1} > proof\nmv proof {R1}\n"
            f"{build}cp note {trace}\n",
            {R1: proof.replace(PROOF, "  sorry\n"),
             "proofs/lakefile.toml": shop()["proofs/lakefile.toml"] + 'srcDir = "."\n'},
        )
        self.assertIn("REFUSED  R1   Lean  the proof is unfinished (sorry)", said)
        self.assertFalse(passed, said)


if __name__ == "__main__":
    unittest.main()
