/-!
What R6 and R7 share: how the rules of the design and the pieces of the build plan are read from a document's lines.
Which line of Markdown a reader takes for a row is given here, not worked out.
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

/-- The lines can be read as these rows: none breaks the reading, and the first row names each column. -/
def ReadsAs (columns : List String) (lines : List Line) (rows : List (List String)) : Prop :=
  Line.broken ∉ lines ∧
    ((lines.filterMap Line.cells = [] ∧ rows = []) ∨
      ∃ header rest, lines.filterMap Line.cells = header :: rest ∧ (∀ name ∈ columns, name ∈ header.map String.toLower) ∧
        rows = rest.map fun row => columns.map fun name => row.getD ((header.map String.toLower).idxOf name) "")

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

/-! How the cases of R6 and R7 write the lines of a document. No rule rests on what follows. -/

/-- A cell as a page shows it. -/
def shown (cell : String) : String :=
  let mark (c : Char) := c == ' ' || c == '*' || c == '`'
  String.ofList ((cell.toList.dropWhile mark).reverse.dropWhile mark).reverse

/-- Reads a line of a document: a row needs no | around it, and "under ..." is text right under a row. -/
def lineOf (text : String) : Option Line :=
  if text.startsWith "broken" then some .broken
  else if text == "none" then some .none
  else if text.startsWith "other" then some .other
  else if text.startsWith "under " then some (.row [shown (text.drop 6).toString])
  else if !text.contains '|' then none
  else
    let cells := text.splitOn "|"
    let cells := if text.startsWith "|" then cells.drop 1 else cells
    let cells := if text.endsWith "|" then cells.dropLast else cells
    some (.row (cells.map shown))

def linesOf (header : List String) (text : String) : Option (List Line) :=
  ((text.splitOn " ; ").filter (· != "nothing")).mapM fun line =>
    if line == "header" then some (Line.row header) else lineOf line
