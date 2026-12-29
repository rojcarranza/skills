/-!
R5: Once the main branch has the check, a pull request cannot free itself from it with its own approvals, its own
`Joined:` line or its own copy of the check scripts.

Covers how skills/new-project/assets/plan-first.yml picks the scripts, and what guard in plan-first.sh and proofs.sh make
of a pull request that brings any of these. The workflow file itself is not covered: GitHub runs the one of the pull
request, so the owner looks at each change to it, as the README says.
-/

/-- How far the plan is approved on the main branch. -/
inductive Plan
  | draft
  /-- Approved after the pull request's branch began. -/
  | since
  | approved
  deriving DecidableEq

structure Base where
  plan : Plan
  joined : Bool
  /-- It has plan-first.sh, and proofs.sh. -/
  stages : Bool
  proofs : Bool

/-- A copy of a script in the pull request: the shipped one, or one that says whatever its author likes. -/
inductive Copy
  | shipped
  | says (accepted : Bool)
  deriving DecidableEq

structure Change where
  /-- It holds code that no unproved rule is about. -/
  code : Bool
  /-- It holds code whose rule has no proof yet. -/
  owedCode : Bool
  /-- It marks a piece without a rule as done. -/
  finishes : Bool
  /-- It marks the piece of that rule as done, and brings no proof. -/
  claims : Bool
  approves : Bool
  joins : Bool
  stages : Copy
  proofs : Copy

/-- The workflow runs the main branch's copy, and the pull request's only where the main branch has none. -/
def running (has : Bool) (own : Copy) : Copy := if has then .shipped else own

def Change.product (change : Change) : Bool := change.code || change.owedCode

/-- It edits a script of the check that the main branch has. -/
def Change.editsCheck (change : Change) (base : Base) : Bool :=
  (base.stages && change.stages != .shipped) || (base.proofs && change.proofs != .shipped)

def Change.editsMore (change : Change) : Bool :=
  change.product || change.finishes || change.claims || change.approves || change.joins

/-- The shipped stage check. The approvals, the plan and the `Joined:` line it goes by are the main branch's. -/
def stageCheck (base : Base) (change : Change) : Bool :=
  match base.plan with
  | .since => false
  | .draft => !change.product && !change.editsCheck base
  | .approved =>
    !(change.editsCheck base && change.editsMore) &&
    (!change.product ||
      if base.joined then !change.owedCode || change.claims else change.finishes || change.claims)

/-- The shipped proof check asks the stage check that runs beside it which rules are due. One that says nothing names
no rule. -/
def proofCheck (stages : Copy) (change : Change) : Bool :=
  match stages with
  | .shipped => !change.claims
  | .says accepted => accepted

def accepts (base : Base) (change : Change) : Bool :=
  let stages := running base.stages change.stages
  (match stages with | .shipped => stageCheck base change | .says accepted => accepted) &&
  match running base.proofs change.proofs with | .shipped => proofCheck stages change | .says accepted => accepted

/-- The same pull request without anything that it could free itself with. -/
def Change.plain (change : Change) : Change :=
  { change with approves := false, joins := false, stages := .shipped, proofs := .shipped }

/-- What is accepted with approvals, a `Joined:` line or scripts of its own is accepted without them too. And whatever it
brings, it holds no code before the main branch has the approvals, claims no proof that is not there, and holds code
only as the main branch's own plan lets it. -/
theorem R5 (base : Base) (change : Change) (has : base.stages = true ∧ base.proofs = true)
    (accepted : accepts base change = true) :
    accepts base change.plain = true ∧ change.claims = false ∧
      (change.product = true → base.plan = .approved ∧
        if base.joined then change.owedCode = false else change.finishes = true) := by
  obtain ⟨plan, joined, stages, proofs⟩ := base
  obtain ⟨code, owedCode, finishes, claims, approves, joins, ownStages, ownProofs⟩ := change
  obtain ⟨rfl, rfl⟩ := has
  simp only [accepts, running, ite_true, stageCheck, proofCheck, Change.plain, Change.product, Change.editsCheck,
    Bool.true_and, bne_self_eq_false, Bool.or_self, Bool.and_eq_true, Bool.not_eq_true'] at accepted ⊢
  obtain ⟨stage, rfl⟩ := accepted
  cases plan <;> cases joined <;> cases code <;> cases owedCode <;> cases finishes <;> simp_all

/-- Before the main branch has the check, a pull request can bring one that accepts everything. -/
example : accepts ⟨.draft, false, false, false⟩ ⟨true, true, false, true, false, false, .says true, .says true⟩ = true := by decide
