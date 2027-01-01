import Rules.Tables

/-!
R6: The stage check of new-project refuses when it cannot read its input, and never passes by default.

Covers guard in skills/new-project/scripts/plan-first.sh, the command that judges a change: the repository, the two commits,
the places of the documents, and on each side the rules, the code they cover, the pieces and the "Joined:" line. Which line of
Markdown a reader takes for a row is given here, not worked out. What the check then makes of a change it has read is given as
one answer: R1, R2 and R4 are about that. R7 has the commands "rules" and "pieces", which the proof check reads.
-/

inductive Joined
  | unset
  | day
  /-- It names no day, or a comment before it never closes. -/
  | unreadable
  deriving DecidableEq

/-- What one commit holds. -/
structure Side where
  joined : Joined
  /-- The design and the build plan say that the owner approved them. -/
  designApproved : Bool
  planApproved : Bool
  /-- The lines under "Rules to prove" and "Pieces". A file that is missing has none. -/
  design : List Line
  plan : List Line

structure Input where
  repository : Bool
  /-- The commit to judge from is named and there, and the change began on its branch. -/
  base : Bool
  related : Bool
  /-- No document is in docs/ and in docs/internal/ at once. -/
  single : Bool
  /-- The change holds product code. -/
  code : Bool
  /-- Every planning document was approved where the change began. -/
  building : Bool
  before : Side
  after : Side

structure Cover where
  name : String
  paths : List String
  deriving DecidableEq

/-- The paths of a rule. Git reads none that starts with a colon or lies outside the project. -/
def coverOf : List String → Option Cover
  | [name, _, _, cell] =>
    let paths := (cell.splitOn ",").map withoutSpaces |>.filter (!·.isEmpty)
    if paths.isEmpty || paths == ["-"] || paths.any (fun path => path.startsWith ":" || path.startsWith "../") then none
    else some { name, paths := if paths == ["none"] then [] else paths }
  | _ => none

def coversOf (lines : List Line) : Option (List Cover) := do
  (← tableOf ["rule", "tool", "in plain words", "covers"] lines).mapM coverOf

structure Reading where
  rules : List Rule
  pieces : List Piece
  covers : List Cover

/-- What is read of one side. The code of the rules matters where the project joined with code, or where the other side
asks for it. -/
def Side.read (side : Side) (asked : Bool) : Option Reading := do
  let rules ← rulesOf side.design
  let pieces ← piecesOf side.plan
  if side.joined = .unreadable then none
  else if side.joined = .day ∨ asked = true then return { rules, pieces, covers := ← coversOf side.design }
  else return { rules, pieces, covers := [] }

/-- An approved document holds its list. A design may say why it has none. -/
def Side.listsThere (side : Side) (reading : Reading) : Bool :=
  (!side.designApproved || !reading.rules.isEmpty || side.design.contains .none) &&
    (!side.planApproved || !reading.pieces.isEmpty)

/-- Code is compared with what was there before. -/
def Input.compares (input : Input) : Bool := input.code && decide (input.before.joined = .day)

/-- Does the check pass, when `judged` says what it makes of the change it has read? -/
def passes (input : Input) (judged : Option Reading → Reading → Bool) : Bool :=
  input.repository && input.base && input.related && input.single &&
    match input.after.read input.compares with
    | none => false
    | some after => input.after.listsThere after &&
      if input.code then input.building && match input.before.read false with
        | none => false
        | some before => judged (some before) after
      else judged none after

/-- One side can be read as this. -/
def Side.Reads (side : Side) (asked : Bool) (reading : Reading) : Prop :=
  (∃ rows, ReadsAs ["rule", "tool", "in plain words"] side.design rows ∧ rows.mapM ruleOf = some reading.rules) ∧
    (reading.rules.map Rule.name).Nodup ∧
    (∃ rows, ReadsAs ["#", "done", "rules"] side.plan rows ∧ rows.mapM pieceOf = some reading.pieces) ∧
    (reading.pieces.map Piece.number).Nodup ∧
    side.joined ≠ .unreadable ∧
    if side.joined = .day ∨ asked = true then
      ∃ rows, ReadsAs ["rule", "tool", "in plain words", "covers"] side.design rows ∧ rows.mapM coverOf = some reading.covers
    else reading.covers = []

theorem covers_read (lines : List Line) (covers : List Cover) :
    coversOf lines = some covers ↔
      ∃ rows, ReadsAs ["rule", "tool", "in plain words", "covers"] lines rows ∧ rows.mapM coverOf = some covers := by
  simp only [← table_reads, coversOf, bind, Option.bind_eq_some_iff]

theorem side_reads (side : Side) (asked : Bool) (reading : Reading) :
    side.read asked = some reading ↔ side.Reads asked reading := by
  have reads : side.Reads asked reading ↔ rulesOf side.design = some reading.rules ∧ piecesOf side.plan = some reading.pieces ∧
      side.joined ≠ .unreadable ∧
      if side.joined = .day ∨ asked = true then coversOf side.design = some reading.covers else reading.covers = [] := by
    rw [rules_read, pieces_read, covers_read]
    simp only [Side.Reads, and_assoc]
  rw [reads]
  unfold Side.read
  obtain ⟨rules, pieces, covers⟩ := reading
  by_cases unreadable : side.joined = .unreadable
  · cases rulesOf side.design <;> cases piecesOf side.plan <;> simp [unreadable]
  by_cases needed : side.joined = .day ∨ asked = true
  · simp only [ite_eq_right unreadable, ite_eq_left needed]
    cases rulesOf side.design <;> cases piecesOf side.plan <;> cases coversOf side.design <;> simp [unreadable]
  · simp only [ite_eq_right unreadable, ite_eq_right needed]
    cases rulesOf side.design <;> cases piecesOf side.plan <;> simp [unreadable, eq_comm]

/-- It passes exactly when all of its input could be read, each approved document holds its list, and what it read is judged
well. Code is judged only where every document was approved before, against what was there then. -/
theorem R6 (input : Input) (judged : Option Reading → Reading → Bool) :
    passes input judged = true ↔
      input.repository = true ∧ input.base = true ∧ input.related = true ∧ input.single = true ∧
      ∃ after, input.after.Reads input.compares after ∧
        (input.after.designApproved = true → after.rules = [] → Line.none ∈ input.after.design) ∧
        (input.after.planApproved = true → after.pieces ≠ []) ∧
        if input.code = true then
          input.building = true ∧ ∃ before, input.before.Reads false before ∧ judged (some before) after = true
        else judged none after = true := by
  simp only [← side_reads]
  have lists (side : Side) (reading : Reading) : side.listsThere reading = true ↔
      (side.designApproved = true → reading.rules = [] → Line.none ∈ side.design) ∧
        (side.planApproved = true → reading.pieces ≠ []) := by
    unfold Side.listsThere
    cases side.designApproved <;> cases side.planApproved <;> cases reading.rules <;> cases reading.pieces <;> simp
  unfold passes
  cases input.after.read input.compares with
  | none => simp
  | some after =>
    simp only [Option.some.injEq, exists_eq_left', Bool.and_eq_true, lists]
    cases input.code <;> cases input.before.read false <;> simp [and_assoc]
