import Rules.Planning

/-!
R1: A new project's change with product code is refused until its planning documents are approved on the main branch.

Covers first_open, documents and the first part of guard in skills/new-project/scripts/plan-first.sh, in the workflow of
assets/plan-first.yml, where the main branch has the check. What main holds is taken where the change began. Which files a change
touches is given here, as Git lists them. What else the check asks of a change is given as one answer.
-/

inductive State
  | draft
  | approved
  deriving DecidableEq

/-- The planning documents at one commit. One that is missing has no state. -/
structure Documents where
  /-- The vision names a small idea. -/
  small : Bool
  vision : Option State
  prd : Placed State
  design : Placed State
  plan : Placed State

/-- The vision is there, and says that it is the only document. -/
def Documents.alone (documents : Documents) : Bool := documents.small && documents.vision.isSome

/-- The state of each document that the project needs. -/
def Documents.needed (documents : Documents) : List (Option State) :=
  if documents.alone then [documents.vision]
  else [documents.vision, documents.prd.read, documents.design.read, documents.plan.read]

def Documents.approved (documents : Documents) : Bool := documents.needed.all (· == some .approved)

def Documents.twice (documents : Documents) : Bool :=
  !documents.alone && (documents.prd.twice || documents.design.twice || documents.plan.twice)

structure Change where
  /-- The main branch where the change began, and as it is now. -/
  began : Documents
  now : Documents
  /-- The documents with the change. -/
  brings : Documents
  /-- The files it adds, edits and removes. -/
  touched : List String

/-- A change from before the approval has to be brought up to date first. -/
def Change.stale (change : Change) : Bool := !change.began.approved && change.now.approved

def accepts (change : Change) (others : Bool) : Bool :=
  !change.brings.twice && !change.stale && (change.touched.all isPlanning || change.began.approved) && others

theorem R1 (change : Change) (others : Bool) (accepted : accepts change others = true) :
    (∃ file ∈ change.touched, isPlanning file = false) → ∀ state ∈ change.began.needed, state = some .approved := by
  rintro ⟨file, touched, code⟩ state needed
  simp only [accepts, Bool.and_eq_true, Bool.or_eq_true, List.all_eq_true] at accepted
  rcases accepted.1.2 with all | approved
  · simp [all file touched] at code
  · simp only [Documents.approved, List.all_eq_true, beq_iff_eq] at approved
    exact approved state needed

/-- Code is accepted once all four are approved, each in either place. -/
example : let done : Documents := ⟨false, some .approved, ⟨some .approved, none⟩, ⟨none, some .approved⟩, ⟨none, some .approved⟩⟩
    accepts ⟨done, done, done, ["src/a"]⟩ true = true := by decide +kernel
