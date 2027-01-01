import Rules.R6

/-- What the check makes of the cases here: pieces and rules name each other, and code keeps both and finishes a piece
unless the project joined with code. -/
def judged (joined : Bool) (before : Option Reading) (after : Reading) : Bool :=
  let named := after.pieces.flatMap Piece.rules
  (after.pieces.isEmpty || (after.rules.all (named.contains ·.name) && named.all (after.rules.map Rule.name).contains)) &&
    match before with
    | none => true
    | some before =>
      let finished := after.pieces.any fun piece => piece.done && !before.pieces.any fun old => old.done && old.number == piece.number
      before.rules.all after.rules.contains &&
        before.pieces.all (fun old => after.pieces.any fun piece =>
          piece.number == old.number && old.rules.all piece.rules.contains && (piece.done || !old.done)) &&
        (joined || finished || after.pieces.all Piece.done)

/-- Reads "what is found // design before // plan before // design after // plan after", where "same" is as before. -/
def inputOf (line : String) : Option Input := do
  let [found, design, plan, newDesign, newPlan] := line.trimAscii.toString.splitOn " // " | none
  let found := found.splitOn " "
  let joined (side : String) : Joined :=
    if found.contains s!"joined-badly-{side}" then .unreadable else if found.contains s!"joined-{side}" then .day else .unset
  let header := ["Rule", "In plain words", "Tool", "Covers"]
  let pieces := ["Done", "#", "Piece", "Rules"]
  let design ← linesOf header design
  let plan ← linesOf pieces plan
  return {
    repository := !found.contains "no-repository"
    base := !found.contains "no-base" && !found.contains "no-such-base"
    related := !found.contains "unrelated"
    single := !found.contains "twice"
    code := found.contains "code"
    building := !found.contains "draft-before"
    before := { joined := joined "before", designApproved := true, planApproved := !found.contains "draft-before", design, plan }
    after := {
      joined := joined "after"
      designApproved := !found.contains "draft-after"
      planApproved := !found.contains "draft-after"
      design := ← if newDesign == "same" then some design else linesOf header newDesign
      plan := ← if newPlan == "same" then some plan else linesOf pieces newPlan } }

def answer (line : String) : String :=
  match inputOf line with
  | none => "unreadable case"
  | some input => if passes input (judged (input.before.joined == .day)) then "passes" else "refuses"

def main : IO Unit := do
  let input ← IO.getStdin
  repeat
    let line ← input.getLine
    if line.isEmpty then break
    IO.println (answer line)
