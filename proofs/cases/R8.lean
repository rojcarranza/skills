import Rules.R8

/-- Reads a line of the list: `| a | b |` is a row, and "lost" and "other" say what else a line can be. -/
def lineOf (text : String) : Option Line :=
  if text.startsWith "|" then
    some (.row (((text.splitOn "|").drop 1).dropLast.map fun cell => cell.trimAscii.toString))
  else if text.startsWith "lost" then some .lost
  else if text.startsWith "other" then some .other
  else none

/-- Reads "what is found ; what is asked ; line ; line ...". -/
def inputOf (line : String) : Option (Input × Bool) := do
  let found :: asked :: lines := line.trimAscii.toString.splitOn " ; " | none
  let lines ← lines.mapM lineOf
  let found := found.splitOn " "
  let asked := asked.splitOn " "
  -- The header is there unless the case says that it brings its own.
  let start := if found.contains "bare" then [] else [Line.row header]
  let input : Input := {
    repository := !found.contains "no-repository"
    list := if found.contains "no-list" then none else some (start ++ lines)
    asked := if asked == ["all"] || asked == ["changed"] then [] else asked
    present := (found.filter (·.startsWith "proof-of-")).map fun word => (word.drop 9).toString
    inside := !found.contains "outside"
  }
  return (input, asked == ["changed"])

/-- In these cases a rule's own check succeeds unless the file it covers says otherwise. -/
def holds (rule : Rule) : Bool := rule.covers != "fails.sh"

/-- The repository holds one older commit, which every case calls aaaaaaa. -/
def compared (rule : Rule) : Compared :=
  if rule.checked == "-" then .differs
  else if rule.checked != "aaaaaaa" || rule.covers == "gone.sh" then .unreadable
  else if rule.covers == "edited.sh" then .differs
  else .same

def answer (line : String) : String :=
  match inputOf line with
  | none => "unreadable case"
  | some (input, asksChanged) =>
    match if asksChanged then changed input compared else check input holds with
    | .passes => "passes"
    | .refuses => "refuses"
    | .stops => "stops"

def main : IO Unit := do
  let input ← IO.getStdin
  repeat
    let line ← input.getLine
    if line.isEmpty then break
    IO.println (answer line)
