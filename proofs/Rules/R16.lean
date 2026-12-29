/-!
R16: A round of the repeat script counts only when tests ran and passed in each copy, and the tests of the two copies
ran at the same time. When other work keeps the computer at least half busy and a round has already counted beside a
second copy, the command alone is enough.

Covers `judge` in skills/repeat-tests/scripts/repeat.py. Moments are whole numbers here, and seconds with a fraction
in the script, which only compares them. How the script reads moments and tests from a runner's output is not covered.
-/

/-- One copy of the command, once it has ended. -/
structure Copy where
  exit : Int
  /-- How many tests ran. -/
  ran : Int
  /-- When the first test started, if the output says so. -/
  began : Option Int
  /-- When the last test ended. -/
  ended : Int

/-- The verdict the script has to give: does the round count? -/
def counts (busy overlapped : Bool) (one : Copy) (second : Option Copy) : Bool :=
  let fine (copy : Copy) := copy.exit == 0 && decide (0 < copy.ran)
  match second with
  | none => fine one && busy && overlapped
  | some two => fine one && fine two &&
      match one.began, two.began with
      | some a, some b => decide (max a b < min one.ended two.ended)
      | _, _ => false

/-- Tests ran, and none failed. -/
def Copy.passed (copy : Copy) : Prop := copy.exit = 0 ∧ 0 < copy.ran

/-- The copy's tests were running from this moment to the next. -/
def Copy.runningAt (copy : Copy) (moment : Int) : Prop :=
  ∃ began, copy.began = some began ∧ began ≤ moment ∧ moment < copy.ended

theorem R16 (busy overlapped : Bool) (one : Copy) (second : Option Copy) :
    counts busy overlapped one second = true ↔
      one.passed ∧
        match second with
        | none => busy = true ∧ overlapped = true
        | some two => two.passed ∧ ∃ moment, one.runningAt moment ∧ two.runningAt moment := by
  unfold Copy.passed Copy.runningAt
  cases second with
  | none => simp [counts, and_assoc]
  | some two =>
    obtain ⟨exit1, ran1, began1, ended1⟩ := one
    obtain ⟨exit2, ran2, began2, ended2⟩ := two
    cases began1 with
    | none => simp [counts]
    | some a =>
      cases began2 with
      | none => simp [counts]
      | some b =>
        simp only [counts, Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq, Option.some.injEq]
        constructor
        · rintro ⟨⟨h1, h2⟩, h⟩
          exact ⟨h1, h2, max a b, ⟨a, rfl, by omega, by omega⟩, ⟨b, rfl, by omega, by omega⟩⟩
        · rintro ⟨h1, h2, moment, ⟨_, rfl, _, _⟩, ⟨_, rfl, _, _⟩⟩
          exact ⟨⟨h1, h2⟩, by omega⟩
