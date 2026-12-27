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
import tempfile
import unittest

from project import CHECK, DRAFT, REFUSING_PORTS, SKILL, Project, documents, run_workflow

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
    "a Java without a compiler": Scenario(
        0, "ok       R2   TLA+  no order of events breaks it", args=("R2",), files=RUNTIME_ONLY,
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

    @unittest.skipUnless(REFUSING_PORTS, "only macOS refuses a program its port in Claude Code's sandbox")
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


class TheWorkflow(unittest.TestCase):
    def test_a_case_uses_what_the_setup_script_installed(self):
        """Intent: proofs/setup.sh installs what the shipped program needs on the check's computer
        (references/proofs.md), so a pull request that adds one with its proof passes."""
        change = {name: text for name, text in shop(done=(1, 2)).items() if "R2" not in name and "/tla/" not in name}
        change["proofs/setup.sh"] = "mkdir -p node_modules\ncp bin/refund.sh node_modules/refund.sh\n"
        change["proofs/cases/R1.sh"] = "exec sh node_modules/refund.sh\n"
        with Project({**CHECK, **documents()}) as project:
            project.branch(change)
            passed, said = run_workflow(project, {"NEW_PROJECT_TOOLS": TOOLS})
        self.assertIn("cases agree with the shipped program", said)
        self.assertTrue(passed, said)


if __name__ == "__main__":
    unittest.main()
