/-!
R10: The check of verify-code passes a rule only when the rule's check is there and succeeds.

Covers skills/verify-code/scripts/check.sh: what each tool needs, and how the whole check ends. What Lean, TLC and a
project's own scripts say is taken as given here: each part of a rule's check comes as missing, failed or succeeded.
-/

/-- The tool of a rule. An app is launched when the project has a script for that. -/
inductive Tool
  | lean
  | tla
  | run (launched : Bool)
  | test

/-- What the check of a rule is made of. -/
inductive Part
  /-- The proof in Lean, that the build accepts. -/
  | proof
  /-- Nothing unfinished or assumed in the proof. -/
  | audit
  /-- The kernel's own reading of the compiled proof. -/
  | kernel
  /-- The list of cases. -/
  | cases
  /-- The reader that answers the cases with the proved definitions. -/
  | reader
  /-- The script that has the shipped program answer them. -/
  | program
  /-- The same answer to each case from both. -/
  | agreement
  /-- The setup that checks the rule on the spec. -/
  | config
  /-- The setup with the step left out, which has to break the rule. -/
  | broken
  | spec
  /-- A spec in which something happens. -/
  | steps
  /-- The broken order, played on the shipped code. -/
  | replay
  | launch
  | health
  /-- The script that drives the app, or the test itself. -/
  | script
  | evidence
  | cleanup

/-- How one part of a rule's check turned out. -/
inductive State
  | missing
  | failed
  | succeeded
  deriving DecidableEq

/-- What the check of a rule needs, by its tool, in the order it is asked for. -/
def Tool.needs : Tool → List Part
  | .lean => [.proof, .audit, .kernel, .cases, .reader, .program, .agreement]
  | .tla => [.config, .broken, .spec, .steps, .replay]
  | .run false => [.health, .script, .evidence]
  | .run true => [.launch, .health, .script, .evidence, .cleanup]
  | .test => [.script]

structure Rule where
  tool : Tool
  /-- A proof lies there that the rule's tool would leave unread. -/
  unread : Bool
  state : Part → State

/-- The first part, in order, that did not succeed. -/
def Rule.stopsAt (rule : Rule) : Option Part :=
  rule.tool.needs.find? fun part => rule.state part != .succeeded

def Rule.ok (rule : Rule) : Bool := !rule.unread && rule.stopsAt.isNone

/-- Does the whole check pass, for the rules asked for? -/
def passes (asked : List Rule) : Bool := !asked.isEmpty && asked.all Rule.ok

/-- The rule's check is there, whole, and each part of it succeeded. -/
def Rule.Holds (rule : Rule) : Prop :=
  rule.unread = false ∧ ∀ part ∈ rule.tool.needs, rule.state part = .succeeded

theorem R10 :
    (∀ rule : Rule, rule.ok = true ↔ rule.Holds) ∧
    ∀ asked : List Rule, passes asked = true ↔ asked ≠ [] ∧ ∀ rule ∈ asked, rule.Holds := by
  have one (rule : Rule) : rule.ok = true ↔ rule.Holds := by
    simp [Rule.ok, Rule.stopsAt, Rule.Holds, List.find?_eq_none]
  refine ⟨one, fun asked => ?_⟩
  simp [passes, one]
