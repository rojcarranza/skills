/-!
R9: The check of the record of agent runs refuses when it cannot read its input, and never passes by default.

Covers the test of the committed record in tests/test_evals.py, and `refusals` in evals/run.py, which it calls. Which
text is JSON, and the hash of the words as they are now, are given here, not worked out. Not covered: a record that
gives a name twice, of which Python reads the last. A record that somebody wrote by hand looks like a real one to this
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
  /-- The names of the cases in evals/. -/
  cases : List String
  /-- The hash of the words, commands and cases as they are now. -/
  words : String
  /-- What evals/result.json holds, or none when the file is missing or its text is no JSON. -/
  file : Option Value

/-- What the record says of one case. -/
structure Ran where
  passes : Value
  runs : Value

structure Record where
  hash : Value
  ran : List (String × Ran)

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
  match value.get "passes", value.get "runs" with
  | some passes, some runs => some { passes, runs }
  | _, _ => none

/-- The results of every case the record names, or none when one of them cannot be read. -/
def allRan : List (String × Value) → Option (List (String × Ran))
  | [] => some []
  | (name, value) :: rest =>
    match ranOf value, allRan rest with
    | some ran, some others => some ((name, ran) :: others)
    | _, _ => none

/-- The record, or none when a part of it cannot be read. -/
def recordOf (value : Value) : Option Record :=
  match value.get "hash", (value.get "cases").bind Value.fields with
  | some hash, some results => (allRan results).map fun ran => { hash, ran }
  | _, _ => none

def Record.shows (record : Record) (name : String) : Bool :=
  match record.ran.lookup name with
  | some ran => ran.passes.isCount needed && ran.runs.isCount needed
  | none => false

def check (input : Input) : Verdict :=
  match input.file.bind recordOf with
  | none => .refuses
  | some record =>
    if !input.cases.isEmpty && record.hash.isText input.words && input.cases.all record.shows then .passes else .refuses

/-- The value names how often a case ran and how often it passed, whatever it says there. -/
def Value.CanRead (value : Value) : Prop :=
  ∃ fields passes runs, value = .object fields ∧ fields.lookup "passes" = some passes ∧ fields.lookup "runs" = some runs

/-- The value says that a case ran as often as it has to, and passed each time. -/
def Value.PassedEach (value : Value) : Prop :=
  ∃ fields, value = .object fields ∧ fields.lookup "passes" = some (.count 3) ∧ fields.lookup "runs" = some (.count 3)

theorem get_iff (key : String) (value found : Value) :
    value.get key = some found ↔ ∃ fields, value = .object fields ∧ fields.lookup key = some found := by
  cases value <;> simp [Value.get]

theorem isText_iff (words : String) (value : Value) : value.isText words = true ↔ value = .text words := by
  cases value <;> simp [Value.isText]

theorem isCount_iff (number : Nat) (value : Value) : value.isCount number = true ↔ value = .count number := by
  cases value <;> simp [Value.isCount]

theorem ranOf_iff (value : Value) (ran : Ran) :
    ranOf value = some ran ↔ value.get "passes" = some ran.passes ∧ value.get "runs" = some ran.runs := by
  obtain ⟨passes, runs⟩ := ran
  unfold ranOf
  cases value.get "passes" <;> cases value.get "runs" <;> simp

theorem canRead_iff (value : Value) : value.CanRead ↔ ∃ ran, ranOf value = some ran := by
  simp only [ranOf_iff, get_iff, Value.CanRead]
  constructor
  · rintro ⟨fields, passes, runs, same, a, b⟩
    exact ⟨⟨passes, runs⟩, ⟨fields, same, a⟩, ⟨fields, same, b⟩⟩
  · rintro ⟨ran, ⟨fields, same, a⟩, ⟨others, same', b⟩⟩
    rw [same] at same'
    cases same'
    exact ⟨fields, ran.passes, ran.runs, same, a, b⟩

theorem allRan_reads (results : List (String × Value)) :
    (∃ ran, allRan results = some ran) ↔ ∀ result ∈ results, result.2.CanRead := by
  induction results with
  | nil => simp [allRan]
  | cons first rest ih =>
    obtain ⟨name, value⟩ := first
    rw [List.forall_mem_cons, ← ih, canRead_iff]
    cases one : ranOf value <;> cases others : allRan rest <;> simp [allRan, one, others]

theorem allRan_lookup {results : List (String × Value)} {ran : List (String × Ran)} (read : allRan results = some ran)
    (name : String) : ran.lookup name = (results.lookup name).bind ranOf := by
  induction results generalizing ran with
  | nil => cases read; rfl
  | cons first rest ih =>
    obtain ⟨this, value⟩ := first
    cases one : ranOf value <;> cases others : allRan rest <;> simp only [allRan, one, others, reduceCtorEq] at read
    cases read
    cases same : name == this <;> simp [List.lookup, same, one, ih others]

theorem shows_iff {results : List (String × Value)} {ran : List (String × Ran)} (read : allRan results = some ran)
    (hash : Value) (name : String) :
    Record.shows { hash, ran } name = true ↔ ∃ value, results.lookup name = some value ∧ value.PassedEach := by
  unfold Record.shows
  simp only [allRan_lookup read]
  cases there : results.lookup name with
  | none => simp
  | some value =>
    simp only [Option.bind_some, Option.some.injEq, exists_eq_left']
    cases one : ranOf value with
    | none =>
      simp only [Bool.false_eq_true, false_iff]
      rintro ⟨fields, rfl, a, b⟩
      have := (ranOf_iff (.object fields) ⟨.count 3, .count 3⟩).2 ⟨a, b⟩
      rw [one] at this
      cases this
    | some ran =>
      obtain ⟨a, b⟩ := (ranOf_iff value ran).1 one
      simp only [Bool.and_eq_true, isCount_iff, needed]
      constructor
      · rintro ⟨p, r⟩
        rw [p] at a
        rw [r] at b
        obtain ⟨fields, rfl, a⟩ := (get_iff _ _ _).1 a
        exact ⟨fields, rfl, a, b⟩
      · rintro ⟨fields, rfl, p, r⟩
        simp only [Value.get] at a b
        rw [p] at a
        rw [r] at b
        exact ⟨(Option.some.inj a).symm, (Option.some.inj b).symm⟩

theorem R9 (input : Input) :
    check input = .passes ↔
      input.cases ≠ [] ∧ ∃ fields results, input.file = some (.object fields) ∧
        fields.lookup "hash" = some (.text input.words) ∧ fields.lookup "cases" = some (.object results) ∧
        (∀ result ∈ results, result.2.CanRead) ∧
        ∀ name ∈ input.cases, ∃ value, results.lookup name = some value ∧ value.PassedEach := by
  obtain ⟨cases, words, file⟩ := input
  constructor
  · intro passed
    unfold check at passed
    cases read : file.bind recordOf with
    | none => simp [read] at passed
    | some record =>
      simp only [read] at passed
      split at passed
      · rename_i all
        simp only [Bool.and_eq_true, Bool.not_eq_true', List.isEmpty_eq_false_iff, isText_iff, List.all_eq_true] at all
        obtain ⟨⟨some_case, same⟩, shown⟩ := all
        obtain ⟨value, rfl, whole⟩ := Option.bind_eq_some_iff.1 read
        unfold recordOf at whole
        split at whole
        · rename_i hash results a b
          obtain ⟨ran, reads, rfl⟩ := Option.map_eq_some_iff.1 whole
          obtain ⟨inner, b, c⟩ := Option.bind_eq_some_iff.1 b
          obtain ⟨fields, rfl, a⟩ := (get_iff _ _ _).1 a
          cases inner <;> cases c
          subst same
          exact ⟨some_case, fields, results, rfl, a, b, (allRan_reads results).1 ⟨ran, reads⟩,
            fun name there => (shows_iff reads _ name).1 (shown name there)⟩
        · cases whole
      · cases passed
  · rintro ⟨some_case, fields, results, rfl, a, b, reads, each⟩
    obtain ⟨ran, read⟩ := (allRan_reads results).2 reads
    have whole : (some (Value.object fields)).bind recordOf = some { hash := .text words, ran } := by
      simp [recordOf, Value.get, Value.fields, a, b, read]
    have shown : cases.all (Record.shows { hash := .text words, ran }) = true :=
      List.all_eq_true.2 fun name there => (shows_iff read _ name).2 (each name there)
    simp [check, whole, shown, Value.isText, some_case]
