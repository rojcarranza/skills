/-!
R8: The check of verify-code refuses when it cannot read its input, and never passes by default.

Covers what skills/verify-code/scripts/check.sh reads: the repository, the list in proofs/RULES.md, the rules it is
asked for, the proofs that are there, and with "changed" what each rule's files are compared with. Which line of
Markdown a reader takes for a row is given here, not worked out. When a rule's own check succeeds is R10.
-/

/-- A line of proofs/RULES.md, as a reader takes it. -/
inductive Line
  | row (cells : List String)
  /-- A line that reads as a row, or as part of one, without the `|` in front that makes it one. -/
  | lost
  | other
  deriving DecidableEq

structure Rule where
  name : String
  covers : String
  checked : String

def isName (cell : String) : Bool :=
  match cell.toList with
  | 'R' :: digits => !digits.isEmpty && digits.all Char.isDigit
  | _ => false

/-- The first characters of a commit, or - for a rule that was never checked. -/
def isCommit (cell : String) : Bool :=
  cell == "-" || (decide (7 ≤ cell.length) && cell.toList.all fun c => c.isDigit || ('a' ≤ c && c ≤ 'f'))

def ruleOf : List String → Option Rule
  | [name, words, tool, covers, checked] =>
    if isName name && words != "" && ["Lean", "TLA+", "Run", "Test"].contains tool && covers != "" && isCommit checked
    then some { name, covers, checked }
    else none
  | _ => none

def Line.cells : Line → Option (List String)
  | .row cells => some cells
  | _ => none

def header : List String := ["Rule", "In plain words", "Tool", "Covers", "Checked"]

/-- The rules of the list, or none when a part of it cannot be read. -/
def rulesOf (lines : List Line) : Option (List Rule) :=
  if lines.contains .lost then none
  else match lines.filterMap Line.cells with
    | [] => none
    | first :: rows =>
      match rows.mapM ruleOf with
      | none => none
      | some rules => if first = header ∧ rules ≠ [] ∧ (rules.map Rule.name).Nodup then some rules else none

/-- What the check finds when it starts. -/
structure Input where
  repository : Bool
  /-- The lines of proofs/RULES.md, or none when the file is missing. -/
  list : Option (List Line)
  /-- The rules named as arguments. With none, every rule is asked for. -/
  asked : List String
  /-- Each rule that has a proof or a case under proofs/. -/
  present : List String
  /-- The folder of the proofs lies in the project. -/
  inside : Bool

inductive Verdict
  | passes
  | refuses
  | stops
  deriving DecidableEq

def Input.rules (input : Input) : Option (List Rule) :=
  if input.repository then input.list.bind rulesOf else none

def Input.asksFor (input : Input) (rule : Rule) : Bool := input.asked.isEmpty || input.asked.contains rule.name

/-- How the check ends, when `holds` says which rule's own check succeeds. -/
def check (input : Input) (holds : Rule → Bool) : Verdict :=
  match input.rules with
  | none => .stops
  | some rules =>
    let names := rules.map Rule.name
    if !input.asked.all names.contains || !input.inside then .stops
    else if input.present.all names.contains && (rules.filter input.asksFor).all holds then .passes
    else .refuses

/-- What came of comparing a rule's files with those of the commit it was checked at. -/
inductive Compared
  /-- The repository lacks the commit, or a covered path matches no file. -/
  | unreadable
  | differs
  | same
  deriving DecidableEq

/-- How "changed" ends. It passes when no covered file changed. -/
def changed (input : Input) (compared : Rule → Compared) : Verdict :=
  match input.rules with
  | none => .stops
  | some rules =>
    if rules.any fun rule => compared rule == .unreadable then .stops
    else if rules.all fun rule => compared rule == .same then .passes
    else .refuses

/-- The input can be read, as these rules: there is a repository with a list, no line of it is lost, its table starts
with the header, each row below is a rule, and no rule is there twice. -/
def Input.ReadsAs (input : Input) (rules : List Rule) : Prop :=
  input.repository = true ∧ rules ≠ [] ∧ (rules.map Rule.name).Nodup ∧
    ∃ lines rows, input.list = some lines ∧ Line.lost ∉ lines ∧
      lines.filterMap Line.cells = header :: rows ∧ rows.mapM ruleOf = some rules

theorem rulesOf_reads (lines : List Line) (rules : List Rule) :
    rulesOf lines = some rules ↔ rules ≠ [] ∧ (rules.map Rule.name).Nodup ∧ Line.lost ∉ lines ∧
      ∃ rows, lines.filterMap Line.cells = header :: rows ∧ rows.mapM ruleOf = some rules := by
  unfold rulesOf
  by_cases lost : Line.lost ∈ lines
  · simp [lost]
  cases found : lines.filterMap Line.cells with
  | nil => simp [lost]
  | cons first rows =>
    cases read : rows.mapM ruleOf with
    | none => simp [lost, read]
    | some those =>
      simp only [List.contains_eq_mem, lost, decide_false, Bool.false_eq_true, ite_false, read, List.cons.injEq]
      constructor
      · intro h
        split at h
        · rename_i sound
          cases h
          exact ⟨sound.2.1, sound.2.2, not_false, rows, ⟨sound.1, rfl⟩, read⟩
        · cases h
      · rintro ⟨some_rule, once, _, _, ⟨start, rfl⟩, same⟩
        rw [read] at same
        cases same
        rw [ite_eq_left ⟨start, some_rule, once⟩]

theorem rules_reads (input : Input) (rules : List Rule) : input.rules = some rules ↔ input.ReadsAs rules := by
  unfold Input.rules Input.ReadsAs
  cases input.repository <;> cases input.list <;> simp [rulesOf_reads]

theorem R8 (input : Input) :
    (∀ holds, check input holds = .passes ↔ ∃ rules, input.ReadsAs rules ∧ input.inside = true ∧
      (∀ name ∈ input.asked, ∃ rule ∈ rules, rule.name = name) ∧
      (∀ name ∈ input.present, ∃ rule ∈ rules, rule.name = name) ∧
      (∃ rule ∈ rules, input.asksFor rule = true) ∧
      ∀ rule ∈ rules, input.asksFor rule = true → holds rule = true) ∧
    ∀ compared, changed input compared = .passes ↔ ∃ rules, input.ReadsAs rules ∧
      ∀ rule ∈ rules, compared rule = .same := by
  constructor
  · intro holds
    unfold check
    cases read : input.rules with
    | none =>
      simp only [reduceCtorEq, false_iff]
      rintro ⟨rules, reads, _⟩
      rw [(rules_reads input rules).2 reads] at read
      cases read
    | some rules =>
      have reads := (rules_reads input rules).1 read
      have only (others) (h : input.ReadsAs others) : others = rules := by
        have := (rules_reads input others).2 h
        rw [read] at this
        exact (Option.some.inj this).symm
      have some_asked (h : ∀ name ∈ input.asked, ∃ rule ∈ rules, rule.name = name) :
          ∃ rule ∈ rules, input.asksFor rule = true := by
        unfold Input.asksFor
        cases asked : input.asked with
        | nil =>
          obtain ⟨rule, rest, rfl⟩ := List.exists_cons_of_ne_nil reads.2.1
          exact ⟨rule, by simp, by simp⟩
        | cons name _ =>
          obtain ⟨rule, there, rfl⟩ := h name (by simp [asked])
          exact ⟨rule, there, by simp⟩
      constructor
      · intro h
        simp only [Bool.or_eq_true, Bool.not_eq_true', Bool.and_eq_true] at h
        split at h
        · cases h
        · split at h
          · rename_i first second
            simp only [not_or, Bool.not_eq_false, List.all_eq_true, List.contains_eq_mem, List.mem_map,
              decide_eq_true_eq, List.mem_filter, and_imp] at first second
            exact ⟨rules, reads, first.2, first.1, second.1, some_asked first.1, second.2⟩
          · cases h
      · rintro ⟨others, others_read, inside, asked, present, _, all⟩
        cases only others others_read
        have a : input.asked.all (rules.map Rule.name).contains = true := by simpa using asked
        have p : input.present.all (rules.map Rule.name).contains = true := by simpa using present
        have r : (rules.filter input.asksFor).all holds = true := by
          simp only [List.all_eq_true, List.mem_filter]
          exact fun rule there => all rule there.1 there.2
        simp [a, p, r, inside]
  · intro compared
    unfold changed
    cases read : input.rules with
    | none =>
      simp only [reduceCtorEq, false_iff]
      rintro ⟨rules, reads, _⟩
      rw [(rules_reads input rules).2 reads] at read
      cases read
    | some rules =>
      have reads := (rules_reads input rules).1 read
      constructor
      · intro h
        simp only at h
        split at h
        · cases h
        · split at h
          · rename_i _ same
            exact ⟨rules, reads, by simpa using same⟩
          · cases h
      · rintro ⟨others, others_read, same⟩
        have := (rules_reads input others).2 others_read
        rw [read] at this
        cases this
        have a : (rules.any fun rule => compared rule == .unreadable) = false := by
          simp only [List.any_eq_false, beq_iff_eq]
          intro rule there
          simp [same rule there]
        have b : (rules.all fun rule => compared rule == .same) = true := by simpa using same
        simp [a, b]
