/-!
R9: The check of the record of agent runs refuses when it cannot read its input, and never passes by default.

Covers the test of the committed record in tests/test_evals.py, and `refusals` in evals/run.py, which it calls. Which
text is JSON, and the hash of the words that each case depends on as they are now, are given here, not worked out. Not
covered: which words a case depends on, which tests/test_evals.py checks, and a record that gives a name twice, of which Python reads the last. A record that somebody wrote by hand looks like a real one to this
check.
-/

/-- What JSON can hold, as far as the check tells it apart. -/
inductive Value
  | object (fields : List (String × Value))
  | text (words : String)
  /-- A number that is whole and not negative, also when it is written as 3.0. -/
  | count (number : Nat)
  /-- Any other number, a list, true, false or null. -/
  | other

/-- What the check finds. -/
structure Input where
  /-- The name of each case in evals/, with the hash of the words it depends on as they are now. -/
  cases : List (String × String)
  /-- What evals/result.json holds, or none when the file is missing or its text is no JSON. -/
  file : Option Value

/-- What the record says of one case. -/
structure Ran where
  hash : Value
  passes : Value
  runs : Value

abbrev Record := List (String × Ran)

inductive Verdict
  | passes
  | refuses
  deriving DecidableEq

/-- How often each case has to run, and to pass. -/
def needed : Nat := 3

def Value.get (key : String) : Value → Option Value
  | .object fields => fields.lookup key
  | _ => none

def Value.fields : Value → Option (List (String × Value))
  | .object fields => some fields
  | _ => none

def Value.isText (words : String) : Value → Bool
  | .text said => said == words
  | _ => false

def Value.isCount (number : Nat) : Value → Bool
  | .count said => said == number
  | _ => false

def ranOf (value : Value) : Option Ran :=
  match value.get "hash", value.get "passes", value.get "runs" with
  | some hash, some passes, some runs => some { hash, passes, runs }
  | _, _, _ => none

/-- The results of every case the record names, or none when one of them cannot be read. -/
def allRan : List (String × Value) → Option Record
  | [] => some []
  | (name, value) :: rest =>
    match ranOf value, allRan rest with
    | some ran, some others => some ((name, ran) :: others)
    | _, _ => none

/-- The record, or none when a part of it cannot be read. -/
def recordOf (value : Value) : Option Record :=
  ((value.get "cases").bind Value.fields).bind allRan

/-- The record shows the case, given by its name and hash, passing with the words as they are now. -/
def Record.shows (record : Record) (case : String × String) : Bool :=
  match record.lookup case.1 with
  | some ran => ran.hash.isText case.2 && ran.passes.isCount needed && ran.runs.isCount needed
  | none => false

def check (input : Input) : Verdict :=
  match input.file.bind recordOf with
  | none => .refuses
  | some record => if !input.cases.isEmpty && input.cases.all record.shows then .passes else .refuses

/-- The value says with which words a case ran, how often it ran and how often it passed, whatever it says there. -/
def Value.CanRead (value : Value) : Prop :=
  ∃ fields hash passes runs, value = .object fields ∧ fields.lookup "hash" = some hash ∧
    fields.lookup "passes" = some passes ∧ fields.lookup "runs" = some runs

/-- The value says that a case ran with these words as often as it has to, and passed each time. -/
def Value.PassedEach (words : String) (value : Value) : Prop :=
  ∃ fields, value = .object fields ∧ fields.lookup "hash" = some (.text words) ∧
    fields.lookup "passes" = some (.count 3) ∧ fields.lookup "runs" = some (.count 3)

theorem get_iff (key : String) (value found : Value) :
    value.get key = some found ↔ ∃ fields, value = .object fields ∧ fields.lookup key = some found := by
  cases value <;> simp [Value.get]

theorem isText_iff (words : String) (value : Value) : value.isText words = true ↔ value = .text words := by
  cases value <;> simp [Value.isText]

theorem isCount_iff (number : Nat) (value : Value) : value.isCount number = true ↔ value = .count number := by
  cases value <;> simp [Value.isCount]

theorem ranOf_iff (value : Value) (ran : Ran) :
    ranOf value = some ran ↔ ∃ fields, value = .object fields ∧ fields.lookup "hash" = some ran.hash ∧
      fields.lookup "passes" = some ran.passes ∧ fields.lookup "runs" = some ran.runs := by
  obtain ⟨hash, passes, runs⟩ := ran
  cases value with
  | object fields =>
    cases a : fields.lookup "hash" <;> cases b : fields.lookup "passes" <;> cases c : fields.lookup "runs" <;>
      simp [ranOf, Value.get, a, b, c]
  | _ => simp [ranOf, Value.get]

theorem canRead_iff (value : Value) : value.CanRead ↔ ∃ ran, ranOf value = some ran := by
  simp only [ranOf_iff, Value.CanRead]
  constructor
  · rintro ⟨fields, hash, passes, runs, all⟩
    exact ⟨⟨hash, passes, runs⟩, fields, all⟩
  · rintro ⟨ran, fields, all⟩
    exact ⟨fields, ran.hash, ran.passes, ran.runs, all⟩

theorem allRan_reads (results : List (String × Value)) :
    (∃ ran, allRan results = some ran) ↔ ∀ result ∈ results, result.2.CanRead := by
  induction results with
  | nil => simp [allRan]
  | cons first rest ih =>
    obtain ⟨name, value⟩ := first
    rw [List.forall_mem_cons, ← ih, canRead_iff]
    cases one : ranOf value <;> cases others : allRan rest <;> simp [allRan, one, others]

theorem allRan_lookup {results : List (String × Value)} {ran : Record} (read : allRan results = some ran)
    (name : String) : ran.lookup name = (results.lookup name).bind ranOf := by
  induction results generalizing ran with
  | nil => cases read; rfl
  | cons first rest ih =>
    obtain ⟨this, value⟩ := first
    cases one : ranOf value <;> cases others : allRan rest <;> simp only [allRan, one, others, reduceCtorEq] at read
    cases read
    cases same : name == this <;> simp [List.lookup, same, one, ih others]

theorem shows_iff {results : List (String × Value)} {ran : Record} (read : allRan results = some ran)
    (case : String × String) :
    ran.shows case = true ↔ ∃ value, results.lookup case.1 = some value ∧ value.PassedEach case.2 := by
  unfold Record.shows
  simp only [allRan_lookup read]
  cases results.lookup case.1 with
  | none => simp
  | some value =>
    simp only [Option.bind_some, Option.some.injEq, exists_eq_left']
    constructor
    · intro shown
      cases one : ranOf value with
      | none => simp [one] at shown
      | some ran =>
        simp only [one, Bool.and_eq_true, isText_iff, isCount_iff, needed] at shown
        obtain ⟨fields, same, a, b, c⟩ := (ranOf_iff value ran).1 one
        exact ⟨fields, same, by rw [a, shown.1.1], by rw [b, shown.1.2], by rw [c, shown.2]⟩
    · rintro ⟨fields, same, all⟩
      have one := (ranOf_iff value ⟨.text case.2, .count 3, .count 3⟩).2 ⟨fields, same, all⟩
      simp [one, Value.isText, Value.isCount, needed]

theorem R9 (input : Input) :
    check input = .passes ↔
      input.cases ≠ [] ∧ ∃ fields results, input.file = some (.object fields) ∧
        fields.lookup "cases" = some (.object results) ∧ (∀ result ∈ results, result.2.CanRead) ∧
        ∀ case ∈ input.cases, ∃ value, results.lookup case.1 = some value ∧ value.PassedEach case.2 := by
  obtain ⟨cases, file⟩ := input
  constructor
  · intro passed
    unfold check at passed
    cases read : file.bind recordOf with
    | none => simp [read] at passed
    | some record =>
      simp only [read] at passed
      split at passed
      · rename_i all
        simp only [Bool.and_eq_true, Bool.not_eq_true', List.isEmpty_eq_false_iff, List.all_eq_true] at all
        obtain ⟨value, rfl, whole⟩ := Option.bind_eq_some_iff.1 read
        obtain ⟨results, held, reads⟩ := Option.bind_eq_some_iff.1 whole
        obtain ⟨inner, there, same⟩ := Option.bind_eq_some_iff.1 held
        obtain ⟨fields, rfl, there⟩ := (get_iff _ _ _).1 there
        cases inner <;> cases same
        exact ⟨all.1, fields, results, rfl, there, (allRan_reads results).1 ⟨record, reads⟩,
          fun case has => (shows_iff reads case).1 (all.2 case has)⟩
      · cases passed
  · rintro ⟨some_case, fields, results, rfl, there, reads, each⟩
    obtain ⟨ran, read⟩ := (allRan_reads results).2 reads
    have whole : (some (Value.object fields)).bind recordOf = some ran := by
      simp [recordOf, Value.get, Value.fields, there, read]
    have shown : cases.all ran.shows = true :=
      List.all_eq_true.2 fun case has => (shows_iff read case).2 (each case has)
    simp [check, whole, shown, some_case]
