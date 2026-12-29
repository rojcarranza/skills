/-!
R12: The book of onboard is not recorded as current while a passage is out of date.

Covers judge, build and done in skills/onboard/scripts/book.sh. A passage is out of date unless the lines it was
written from are known to read the same today. Here a file's change comes as the steps from its old text to its new
one, and Git shows each step that is no `keep` as a hunk. That Git's hunks are true to the two texts is not covered.
-/

/-- One step from the old text of a file to today's. -/
inductive Step
  | keep (lines : List String)
  | swap (old new : List String)

def Step.old : Step → List String
  | .keep lines => lines
  | .swap old _ => old

def Step.new : Step → List String
  | .keep lines => lines
  | .swap _ new => new

def before (steps : List Step) : List String := steps.flatMap Step.old
def after (steps : List Step) : List String := steps.flatMap Step.new

/-- A change as Git names it: the first old line it removes, or the line it comes after when it removes none, and how
many lines it removes and adds. -/
structure Hunk where
  start : Nat
  old : Nat
  new : Nat

/-- The hunks of the steps, when `above` old lines come before them. -/
def hunks (above : Nat) : List Step → List Hunk
  | [] => []
  | .keep lines :: rest => hunks (above + lines.length) rest
  | .swap old new :: rest =>
    { start := if old.isEmpty then above else above + 1, old := old.length, new := new.length } ::
      hunks (above + old.length) rest

/-- The hunk removes one of the lines, or puts lines between them. -/
def Hunk.touches (hunk : Hunk) (first last : Nat) : Bool :=
  if hunk.old = 0 then decide (first ≤ hunk.start ∧ hunk.start < last)
  else decide (hunk.start ≤ last ∧ first ≤ hunk.start + hunk.old - 1)

/-- How far the hunks above a line move it down. -/
def shift (first : Nat) : List Hunk → Int
  | [] => 0
  | hunk :: rest => (if hunk.start < first then (hunk.new : Int) - hunk.old else 0) + shift first rest

/-- What Git shows today of a file that a passage names, against the commit it was written at. -/
inductive Today
  /-- No such file today, or none at that commit, or a commit that the repository lacks. -/
  | gone
  /-- Changed, and Git shows no lines of it. -/
  | unshown
  | steps (steps : List Step)

/-- Lines of one file that a passage was written from. -/
structure Source where
  today : Today
  first : Nat
  last : Nat

/-- Where the lines start today, or none when they are not known to read the same. -/
def Source.found (source : Source) : Option Int :=
  match source.today with
  | .gone | .unshown => none
  | .steps steps =>
    let all := hunks 0 steps
    if 1 ≤ source.first ∧ source.first ≤ source.last ∧ source.last ≤ (before steps).length ∧
        ¬ all.any fun hunk => hunk.touches source.first source.last
    then some (source.first + shift source.first all)
    else none

/-- The passages of a book, each with its sources. -/
abbrev Book := List (List Source)

def upToDate (book : Book) : Bool :=
  !book.isEmpty && book.all fun passage => !passage.isEmpty && passage.all fun source => source.found.isSome

/-- What a person runs. -/
inductive Command
  /-- "build", for a book that was never recorded as current, or for one that was. -/
  | build (first : Bool)
  /-- "done", after an update was begun or without one. -/
  | done (begun : Bool)

/-- Is the book recorded as current at today's commit? -/
def records (command : Command) (book : Book) : Bool :=
  match command with
  | .build first => first && upToDate book
  | .done begun => begun && upToDate book

/-- Each line reads the same today as when the passage was written, and they still stand together. -/
def Source.ReadsTheSame (source : Source) : Prop :=
  ∃ steps start, source.today = .steps steps ∧ 1 ≤ source.first ∧ source.first ≤ source.last ∧
    source.last ≤ (before steps).length ∧
    ∀ line, source.first ≤ line → line ≤ source.last →
      ∃ text, (before steps)[line - 1]? = some text ∧ (after steps)[start + (line - source.first)]? = some text

theorem start_ge (steps : List Step) : ∀ above, ∀ hunk ∈ hunks above steps, above ≤ hunk.start := by
  induction steps with
  | nil => simp [hunks]
  | cons step rest ih =>
    intro above hunk there
    cases step with
    | keep lines => have := ih _ hunk there; omega
    | swap old new =>
      rcases List.mem_cons.1 there with rfl | there
      · dsimp only; split <;> omega
      · have := ih _ hunk there; omega

theorem no_shift (first : Nat) (all : List Hunk) (below : ∀ hunk ∈ all, first ≤ hunk.start) : shift first all = 0 := by
  induction all with
  | nil => rfl
  | cons hunk rest ih =>
    have one := below hunk (by simp)
    have := ih fun other there => below other (by simp [there])
    simp only [shift, this]
    split <;> omega

/-- A line that no hunk touches is found again, as far down as the hunks above moved it. -/
theorem moved (steps : List Step) (first last line : Nat) (h1 : first ≤ line) (h2 : line ≤ last) :
    ∀ above, above < line → line ≤ above + (before steps).length →
      (∀ hunk ∈ hunks above steps, hunk.touches first last = false) →
      ∃ now : Nat, (now : Int) = (line : Int) - above - 1 + shift first (hunks above steps) ∧
        (after steps)[now]? = (before steps)[line - above - 1]? := by
  induction steps with
  | nil => intro above a b; simp [before] at b; omega
  | cons step rest ih =>
    intro above a b untouched
    have parts_old : before (step :: rest) = step.old ++ before rest := rfl
    have parts_new : after (step :: rest) = step.new ++ after rest := rfl
    rw [parts_old, List.length_append] at b
    rw [parts_old, parts_new]
    cases step with
    | keep lines =>
      simp only [Step.old, Step.new, hunks] at *
      by_cases inside : line ≤ above + lines.length
      · refine ⟨line - above - 1, ?_, ?_⟩
        · rw [no_shift]
          · omega
          · intro hunk there; have := start_ge _ _ hunk there; omega
        · rw [List.getElem?_append_left (by omega), List.getElem?_append_left (by omega)]
      · obtain ⟨now, place, same⟩ := ih (above + lines.length) (by omega) (by omega) untouched
        refine ⟨lines.length + now, by omega, ?_⟩
        rw [List.getElem?_append_right (by omega), List.getElem?_append_right (by omega)]
        have e1 : lines.length + now - lines.length = now := by omega
        have e2 : line - above - 1 - lines.length = line - (above + lines.length) - 1 := by omega
        rw [e1, e2, same]
    | swap old new =>
      simp only [Step.old, Step.new, hunks] at *
      have here := untouched _ (List.mem_cons_self ..)
      have rest_untouched := fun hunk there => untouched hunk (List.mem_cons_of_mem _ there)
      have far : above + old.length < first ∨ (old.length = 0 ∧ above < first) := by
        cases old with
        | nil =>
          simp only [Hunk.touches, List.isEmpty_nil, List.length_nil, ite_true, decide_eq_false_iff_not] at here
          right; exact ⟨rfl, by omega⟩
        | cons one more =>
          simp only [Hunk.touches, List.isEmpty_cons, List.length_cons, Bool.false_eq_true, ite_false,
            Nat.add_eq_zero_iff, Nat.one_ne_zero, and_false, decide_eq_false_iff_not] at here
          left; simp only [List.length_cons]; omega
      obtain ⟨now, place, same⟩ := ih (above + old.length) (by omega) (by omega) rest_untouched
      refine ⟨new.length + now, ?_, ?_⟩
      · have above_it : (if old.isEmpty then above else above + 1) < first := by
          cases old with
          | nil => simp at far ⊢; omega
          | cons one more => simp at far ⊢; omega
        simp only [shift, above_it, ite_true]
        omega
      · rw [List.getElem?_append_right (by omega), List.getElem?_append_right (by omega)]
        have e1 : new.length + now - new.length = now := by omega
        have e2 : line - above - 1 - old.length = line - (above + old.length) - 1 := by omega
        rw [e1, e2, same]

theorem found_reads (source : Source) (found : source.found.isSome = true) : source.ReadsTheSame := by
  unfold Source.found at found
  cases today : source.today with
  | gone => simp [today] at found
  | unshown => simp [today] at found
  | steps steps =>
    simp only [today] at found
    split at found
    · rename_i sound
      obtain ⟨one, order, inside, untouched⟩ := sound
      have untouched : ∀ hunk ∈ hunks 0 steps, hunk.touches source.first source.last = false := by
        simpa using untouched
      obtain ⟨start, place, _⟩ := moved steps source.first source.last source.first (Nat.le_refl _) order 0
        (by omega) (by omega) untouched
      refine ⟨steps, start, today, one, order, inside, fun line above below => ?_⟩
      obtain ⟨now, there, same⟩ := moved steps source.first source.last line above below 0 (by omega) (by omega) untouched
      have e : start + (line - source.first) = now := by omega
      have bound : line - 1 < (before steps).length := by omega
      refine ⟨(before steps)[line - 1], List.getElem?_eq_getElem bound, ?_⟩
      rw [e, same]
      exact List.getElem?_eq_getElem bound
    · simp at found

theorem R12 (command : Command) (book : Book) (recorded : records command book = true) :
    book ≠ [] ∧ ∀ passage ∈ book, passage ≠ [] ∧ ∀ source ∈ passage, source.ReadsTheSame := by
  have current : upToDate book = true := by
    unfold records at recorded
    cases command <;> simp_all
  simp only [upToDate, Bool.and_eq_true, Bool.not_eq_true', List.isEmpty_eq_false_iff, List.all_eq_true] at current
  exact ⟨current.1, fun passage there => ⟨(current.2 passage there).1, fun source named =>
    found_reads source ((current.2 passage there).2 source named)⟩⟩

/-- A book can be recorded: a line above the passage's lines was removed, and two were added. -/
example : records (.done true)
    [[⟨.steps [.swap ["a"] ["x", "y"], .keep ["b", "c"]], 2, 3⟩]] = true := by decide
