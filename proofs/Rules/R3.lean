/-!
R3: A piece is not accepted as done while one of its rules has a proof that is missing, unfinished or failing.

Covers skills/new-project/scripts/proofs.sh, and how plan-first.sh and the workflow in assets/plan-first.yml use it on
a pull request. What Lean, TLC and a project's own scripts say is taken as given: each part of a proof comes as
missing, failed or succeeded. How the documents are read is R7.
-/

inductive Tool
  | lean
  | tla
  deriving DecidableEq

/-- What the proof of a rule is made of. -/
inductive Part
  /-- The proof in Lean, that the build accepts. -/
  | proof
  /-- Nothing unfinished or assumed in the proof. -/
  | audit
  /-- The kernel's own reading of the compiled proof. -/
  | kernel
  /-- The setup that checks the rule on the spec. -/
  | config
  /-- The setup with the step left out, which has to break the rule. -/
  | broken
  | spec
  /-- A spec in which something happens. -/
  | steps
  /-- The list of cases. -/
  | cases
  /-- The reader that answers the cases with the proved definitions. -/
  | reader
  /-- The script that has the shipped program answer them. -/
  | program
  /-- The same answer to each case from both. -/
  | agreement
  /-- The broken order, played on the shipped code. -/
  | replay
  deriving DecidableEq

inductive State
  | missing
  | failed
  | succeeded
  deriving DecidableEq

structure Rule where
  name : String
  tool : Tool
  state : Part → State

/-- The proof of the design, in the order its parts are asked for. -/
def Tool.design : Tool → List Part
  | .lean => [.proof, .audit, .kernel]
  | .tla => [.config, .broken, .spec, .steps]

/-- What ties that proof to the shipped code. -/
def Tool.tie : Tool → List Part
  | .lean => [.cases, .reader, .program, .agreement]
  | .tla => [.replay]

/-- The file that says a proof was begun, and the script that says it was tied to the shipped code. -/
def Tool.source : Tool → Part
  | .lean => .proof
  | .tla => .config

def Tool.script : Tool → Part
  | .lean => .program
  | .tla => .replay

inductive Result
  | ok
  /-- No proof is there and none is due yet. -/
  | later
  | refused
  deriving DecidableEq

def Rule.succeeds (rule : Rule) (parts : List Part) : Bool := parts.all fun part => rule.state part == .succeeded

/-- What the proof check says of one rule. -/
def Rule.result (rule : Rule) (due : Bool) : Result :=
  if rule.state rule.tool.source = .missing then if due then .refused else .later
  else if !rule.succeeds rule.tool.design then .refused
  else if (due || rule.state rule.tool.script != .missing) && !rule.succeeds rule.tool.tie then .refused
  else .ok

structure Piece where
  done : Bool
  rules : List String

def due (pieces : List Piece) (rule : Rule) : Bool :=
  pieces.any fun piece => piece.done && piece.rules.contains rule.name

/-- Is a pull request accepted that ends with these rules and pieces? -/
def accepts (rules : List Rule) (pieces : List Piece) : Bool :=
  (pieces.all fun piece => piece.rules.all (rules.map Rule.name).contains) &&
    (rules.all fun rule => pieces.any fun piece => piece.rules.contains rule.name) &&
    rules.all fun rule => rule.result (due pieces rule) != .refused

/-- Every part of the proof is there and succeeded: the proof of the design, and what ties it to the shipped code. -/
def Rule.Proved (rule : Rule) : Prop :=
  match rule.tool with
  | .lean => ∀ part ∈ [Part.proof, .audit, .kernel, .cases, .reader, .program, .agreement], rule.state part = .succeeded
  | .tla => ∀ part ∈ [Part.config, .broken, .spec, .steps, .replay], rule.state part = .succeeded

theorem R3 (rules : List Rule) (pieces : List Piece) (accepted : accepts rules pieces = true) :
    ∀ piece ∈ pieces, piece.done = true → ∀ name ∈ piece.rules,
      (∃ rule ∈ rules, rule.name = name) ∧ ∀ rule ∈ rules, rule.name = name → rule.Proved := by
  intro piece there done name named
  simp only [accepts, Bool.and_eq_true, List.all_eq_true] at accepted
  obtain ⟨⟨listed, _⟩, good⟩ := accepted
  refine ⟨by simpa using listed piece there name named, ?_⟩
  rintro rule ruled rfl
  have is_due : due pieces rule = true := by
    simp only [due, List.any_eq_true, Bool.and_eq_true]
    exact ⟨piece, there, done, by simpa using named⟩
  have verdict := good rule ruled
  rw [is_due] at verdict
  obtain ⟨name, tool, state⟩ := rule
  unfold Rule.Proved
  cases tool <;> simp only [Rule.result, Tool.source, Tool.script, Tool.design, Tool.tie, Rule.succeeds, List.all_cons,
    List.all_nil, Bool.and_true, Bool.true_or, Bool.true_and, ite_true] at verdict ⊢ <;>
    (split at verdict
     · simp at verdict
     · split at verdict
       · simp at verdict
       · split at verdict
         · simp at verdict
         · simp_all)

/-- A piece can be accepted as done. -/
example : accepts [⟨"R1", .lean, fun _ => .succeeded⟩] [⟨true, ["R1"]⟩] = true := by decide
