import Rules.Planning

/-!
R2: A rule to prove is changed or dropped only by a pull request that holds no product code.

Covers the rules in judge_build in skills/new-project/scripts/plan-first.sh, in the workflow of assets/plan-first.yml, on a
project whose plan is approved on the main branch. Code before that approval is R1, and a list that cannot be read is R6.
Which files a change touches is given here, as Git lists them. What else the check asks of a change is given as one answer.
-/

structure Rule where
  name : String
  tool : String
  words : String
  deriving DecidableEq

structure Change where
  /-- The rules that the design lists on the main branch and with the change, in the places where it is. -/
  before : Placed (List Rule)
  after : Placed (List Rule)
  /-- The files it adds, edits and removes. -/
  touched : List String

def listed (design : Placed (List Rule)) : List Rule := design.read.getD []

/-- Under its name the change still lists the same rule. -/
def Change.keeps (change : Change) (rule : Rule) : Bool :=
  (listed change.after).find? (·.name == rule.name) == some rule

def accepts (change : Change) (others : Bool) : Bool :=
  !change.after.twice && (change.touched.all isPlanning || (listed change.before).all change.keeps) && others

theorem R2 (change : Change) (others : Bool) (accepted : accepts change others = true) :
    (∃ rule ∈ listed change.before, rule ∉ listed change.after) → ∀ file ∈ change.touched, isPlanning file = true := by
  rintro ⟨rule, before, gone⟩
  simp only [accepts, Bool.and_eq_true, Bool.or_eq_true, List.all_eq_true] at accepted
  rcases accepted.1.2 with all | kept
  · exact all
  · have := kept rule before
    simp only [Change.keeps, beq_iff_eq] at this
    exact absurd (List.mem_of_find?_eq_some this) gone

/-- A move of the whole list beside code is accepted, and so is a new rule. -/
example : let one : Rule := ⟨"R1", "Lean", "It adds up."⟩
    accepts ⟨⟨some [one], none⟩, ⟨none, some [⟨"R2", "Lean", "It ends."⟩, one]⟩, ["src/a"]⟩ true = true := by decide +kernel
