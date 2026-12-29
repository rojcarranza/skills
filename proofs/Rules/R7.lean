/-!
R7: The proof check of new-project refuses when it cannot read its input, and never passes by default.

Covers what skills/new-project/scripts/proofs.sh reads, through plan-first.sh and by itself: the repository, the commit
to judge, the rules of the design, the pieces of the build plan, the rules it is asked for, and the proofs that are
there. Which line of Markdown a reader takes for a row is given here, not worked out. When a rule's own proof is
complete is R3.
-/

/-- A line under "Rules to prove" or "Pieces", as a reader takes it. -/
inductive Line
  | row (cells : List String)
  /-- It opens a comment or a code block that does not end where a reader sees it end. -/
  | broken
  /-- "None: ..." says why there is no rule. -/
  | none
  | other
  deriving DecidableEq

def Line.cells : Line → Option (List String)
  | .row cells => some cells
  | _ => .none

def holds (word text : String) : Bool := decide (1 < (text.splitOn word).length)

def isNumber (cell : String) : Bool := !cell.isEmpty && cell.all Char.isDigit

def isName (cell : String) : Bool := cell.startsWith "R" && isNumber (cell.drop 1).toString

def withoutSpaces (cell : String) : String := String.ofList (cell.toList.filter (· != ' '))

/-- The rows of a table, each as the cells under the named columns, or none when a line breaks the reading or the table
lacks a column. A cell that is not there reads as empty. -/
def tableOf (columns : List String) (lines : List Line) : Option (List (List String)) :=
  if lines.contains .broken then .none
  else match lines.filterMap Line.cells with
    | [] => some []
    | header :: rows =>
      let header := header.map String.toLower
      if columns.all header.contains then some (rows.map fun row => columns.map fun name => row.getD (header.idxOf name) "")
      else .none

structure Rule where
  name : String
  lean : Bool
  deriving DecidableEq

def ruleOf : List String → Option Rule
  | [name, tool, words] =>
    let (lean, tla) := (holds "lean" tool.toLower, holds "tla" tool.toLower)
    if isName name && lean != tla && decide (10 ≤ words.length) then some { name, lean } else none
  | _ => none

structure Piece where
  number : String
  done : Bool
  rules : List String
  deriving DecidableEq

def pieceOf : List String → Option Piece
  | [number, mark, rules] =>
    let mark := withoutSpaces mark.toLower
    let rules := withoutSpaces rules
    let names := if rules.toLower == "none" then [] else rules.splitOn ","
    if isNumber number && (mark == "[x]" || mark == "[]") && names.all isName
    then some { number, done := mark == "[x]", rules := names }
    else none
  | _ => none

def rulesOf (lines : List Line) : Option (List Rule) := do
  let rules ← (← tableOf ["rule", "tool", "in plain words"] lines).mapM ruleOf
  if (rules.map Rule.name).Nodup then some rules else none

def piecesOf (lines : List Line) : Option (List Piece) := do
  let pieces ← (← tableOf ["#", "done", "rules"] lines).mapM pieceOf
  if (pieces.map Piece.number).Nodup then some pieces else none

/-- The commit that the check is told to judge. Without one it reads the files that are there. -/
inductive Commit
  | unset
  | unknown
  | known

structure Input where
  repository : Bool
  commit : Commit
  /-- The design says that the owner approved it. -/
  approved : Bool
  /-- The lines under "Rules to prove". A file that is missing has none. -/
  design : List Line
  plan : List Line
  /-- The rules named as arguments. With none, every rule is asked for. -/
  asked : List String
  /-- Each rule that has a proof under proofs/. -/
  present : List String
  /-- The folder of the proofs lies in the project. It matters where the check deletes an old build there. -/
  inside : Bool
  fresh : Bool
  /-- The folders of the proofs can be listed, and the commit holds each file that a proof needs, with the text it has
  here. -/
  listed : Bool
  committed : Bool

inductive Verdict
  | passes
  | refuses
  | stops
  deriving DecidableEq

def Input.asksFor (input : Input) (rule : Rule) : Bool := input.asked.isEmpty || input.asked.contains rule.name

/-- A commit is named, so what is there has to be what the commit holds. -/
def Input.judgesCommit (input : Input) : Bool := match input.commit with | .unset => false | _ => true

def Input.read (input : Input) : Option (List Rule × List Piece) :=
  match input.repository, input.commit with
  | false, _ | _, .unknown => none
  | _, _ => do return (← rulesOf input.design, ← piecesOf input.plan)

/-- How the check ends, when `proved` says which rule is not refused with these pieces. -/
def check (input : Input) (proved : List Piece → Rule → Bool) : Verdict :=
  match input.read with
  | none => .stops
  | some (rules, pieces) =>
    let names := rules.map Rule.name
    if rules.isEmpty && input.approved && !input.design.contains .none then .stops
    else if !input.asked.all names.contains then .stops
    else if rules.isEmpty then if input.present.isEmpty then .passes else .refuses
    else if (input.judgesCommit || input.fresh) && !input.inside then .stops
    else if input.judgesCommit && !input.listed then .stops
    else if input.judgesCommit && !input.committed then .refuses
    else if input.present.all names.contains && (rules.filter input.asksFor).all (proved pieces) then .passes
    else .refuses

/-- The lines can be read as these rows: none breaks the reading, and the first row names each column. -/
def ReadsAs (columns : List String) (lines : List Line) (rows : List (List String)) : Prop :=
  Line.broken ∉ lines ∧
    ((lines.filterMap Line.cells = [] ∧ rows = []) ∨
      ∃ header rest, lines.filterMap Line.cells = header :: rest ∧ (∀ name ∈ columns, name ∈ header.map String.toLower) ∧
        rows = rest.map fun row => columns.map fun name => row.getD ((header.map String.toLower).idxOf name) "")

/-- The whole input can be read, as these rules and pieces. -/
def Input.Reads (input : Input) (rules : List Rule) (pieces : List Piece) : Prop :=
  input.repository = true ∧ input.commit ≠ .unknown ∧
    (∃ rows, ReadsAs ["rule", "tool", "in plain words"] input.design rows ∧ rows.mapM ruleOf = some rules) ∧
    (rules.map Rule.name).Nodup ∧
    (∃ rows, ReadsAs ["#", "done", "rules"] input.plan rows ∧ rows.mapM pieceOf = some pieces) ∧
    (pieces.map Piece.number).Nodup

theorem table_reads (columns : List String) (lines : List Line) (rows : List (List String)) :
    tableOf columns lines = some rows ↔ ReadsAs columns lines rows := by
  unfold tableOf ReadsAs
  by_cases broken : Line.broken ∈ lines
  · simp [broken]
  cases found : lines.filterMap Line.cells with
  | nil => simp [broken, eq_comm]
  | cons header rest =>
    simp only [List.contains_eq_mem, broken, decide_false, Bool.false_eq_true, ite_false, not_false_eq_true, true_and,
      reduceCtorEq, false_and, false_or, List.cons.injEq, List.all_eq_true, decide_eq_true_eq]
    constructor
    · intro h
      split at h
      · rename_i all; cases h; exact ⟨header, rest, ⟨rfl, rfl⟩, all, rfl⟩
      · cases h
    · rintro ⟨_, _, ⟨rfl, rfl⟩, all, rfl⟩
      rw [ite_eq_left all]

theorem rules_read (lines : List Line) (rules : List Rule) :
    rulesOf lines = some rules ↔ (∃ rows, ReadsAs ["rule", "tool", "in plain words"] lines rows ∧
      rows.mapM ruleOf = some rules) ∧ (rules.map Rule.name).Nodup := by
  simp only [← table_reads, rulesOf, bind, Option.bind_eq_some_iff]
  constructor
  · rintro ⟨rows, table, those, read, h⟩
    split at h
    · rename_i once; cases h; exact ⟨⟨rows, table, read⟩, once⟩
    · cases h
  · rintro ⟨⟨rows, table, read⟩, once⟩
    exact ⟨rows, table, rules, read, by rw [ite_eq_left once]⟩

theorem pieces_read (lines : List Line) (pieces : List Piece) :
    piecesOf lines = some pieces ↔ (∃ rows, ReadsAs ["#", "done", "rules"] lines rows ∧
      rows.mapM pieceOf = some pieces) ∧ (pieces.map Piece.number).Nodup := by
  simp only [← table_reads, piecesOf, bind, Option.bind_eq_some_iff]
  constructor
  · rintro ⟨rows, table, those, read, h⟩
    split at h
    · rename_i once; cases h; exact ⟨⟨rows, table, read⟩, once⟩
    · cases h
  · rintro ⟨⟨rows, table, read⟩, once⟩
    exact ⟨rows, table, pieces, read, by rw [ite_eq_left once]⟩

theorem read_reads (input : Input) (rules : List Rule) (pieces : List Piece) :
    input.read = some (rules, pieces) ↔ input.Reads rules pieces := by
  have reads : input.Reads rules pieces ↔ input.repository = true ∧ input.commit ≠ .unknown ∧
      rulesOf input.design = some rules ∧ piecesOf input.plan = some pieces := by
    rw [rules_read, pieces_read]
    simp only [Input.Reads, and_assoc]
  rw [reads]
  unfold Input.read
  cases input.repository <;> cases input.commit <;>
    cases rulesOf input.design <;> cases piecesOf input.plan <;> simp

/-- It passes exactly when all of its input could be read, a missing list of rules is explained or not due yet, every
rule asked for and every proof that is there is one of the design's, what is there of the proofs is the commit's when it
judges one, and no rule asked for is refused. -/
theorem R7 (input : Input) (proved : List Piece → Rule → Bool) :
    check input proved = .passes ↔ ∃ rules pieces, input.Reads rules pieces ∧
      (rules = [] → input.approved = false ∨ Line.none ∈ input.design) ∧
      (∀ name ∈ input.asked, ∃ rule ∈ rules, rule.name = name) ∧
      (∀ name ∈ input.present, ∃ rule ∈ rules, rule.name = name) ∧
      (rules ≠ [] → input.judgesCommit = true ∨ input.fresh = true → input.inside = true) ∧
      (rules ≠ [] → input.judgesCommit = true → input.listed = true ∧ input.committed = true) ∧
      ∀ rule ∈ rules, input.asksFor rule = true → proved pieces rule = true := by
  have step (rules : List Rule) (pieces : List Piece) (read : input.read = some (rules, pieces)) :
      check input proved = .passes ↔
        (rules = [] → input.approved = false ∨ Line.none ∈ input.design) ∧
        (∀ name ∈ input.asked, ∃ rule ∈ rules, rule.name = name) ∧
        (∀ name ∈ input.present, ∃ rule ∈ rules, rule.name = name) ∧
        (rules ≠ [] → input.judgesCommit = true ∨ input.fresh = true → input.inside = true) ∧
        (rules ≠ [] → input.judgesCommit = true → input.listed = true ∧ input.committed = true) ∧
        ∀ rule ∈ rules, input.asksFor rule = true → proved pieces rule = true := by
    have listed (names : List String) : names.all (rules.map Rule.name).contains = true ↔
        ∀ name ∈ names, ∃ rule ∈ rules, rule.name = name := by simp
    have all : (rules.filter input.asksFor).all (proved pieces) = true ↔
        ∀ rule ∈ rules, input.asksFor rule = true → proved pieces rule = true := by
      simp only [List.all_eq_true, List.mem_filter]
      exact ⟨fun h rule there asked => h rule ⟨there, asked⟩, fun h rule both => h rule both.1 both.2⟩
    rw [← listed, ← listed, ← all]
    unfold check
    simp only [read]
    cases rules with
    | nil =>
      cases input.asked <;> cases input.present <;> cases input.approved <;>
        cases said : input.design.contains Line.none <;> simp_all
    | cons rule rest =>
      generalize input.asked.all ((rule :: rest).map Rule.name).contains = asked
      generalize input.present.all ((rule :: rest).map Rule.name).contains = present
      generalize ((rule :: rest).filter input.asksFor).all (proved pieces) = proofs
      simp only [List.isEmpty_cons, Bool.false_and, Bool.false_eq_true, ite_false, reduceCtorEq, false_implies, true_and,
        ne_eq, not_false_eq_true, true_implies]
      generalize input.judgesCommit = judges
      generalize input.fresh = fresh
      generalize input.inside = inside
      generalize input.listed = lists
      generalize input.committed = commits
      cases asked <;> cases judges <;> cases fresh <;> cases inside <;> simp <;>
        cases lists <;> cases commits <;> cases present <;> cases proofs <;> simp
  constructor
  · intro passes
    cases read : input.read with
    | none => simp [check, read] at passes
    | some both =>
      obtain ⟨rules, pieces⟩ := both
      exact ⟨rules, pieces, (read_reads _ _ _).1 read, (step rules pieces read).1 passes⟩
  · rintro ⟨rules, pieces, reads, rest⟩
    exact (step rules pieces ((read_reads _ _ _).2 reads)).2 rest
