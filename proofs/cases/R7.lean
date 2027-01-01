import Rules.R7

/-- Reads "what is found // what is asked // lines of the design // lines of the build plan". -/
def inputOf (line : String) : Option (Input × (List Piece → Rule → Bool)) := do
  let [found, asked, design, plan] := line.trimAscii.toString.splitOn " // " | none
  let found := found.splitOn " "
  let named (word : String) : List String := (found.filter (·.startsWith word)).map fun one => (one.drop word.length).toString
  let input : Input := {
    repository := !found.contains "no-repository"
    commit := if found.contains "commit" then .known else if found.contains "no-such-commit" then .unknown else .unset
    single := !found.contains "twice-design" && !found.contains "twice-plan"
    approved := !found.contains "draft" && !found.contains "no-design"
    design := ← linesOf ["Rule", "In plain words", "Tool"] design
    plan := ← linesOf ["Done", "#", "Piece", "Rules"] plan
    asked := if asked == "all" then [] else if asked == "an-empty-word" then [""] else asked.splitOn " "
    present := named "proved-" ++ named "fails-"
    inside := !found.contains "outside"
    fresh := found.contains "fresh"
    listed := !found.contains "unlistable"
    committed := !["uncommitted", "other-text", "not-here"].any found.contains
  }
  -- In these cases a rule is refused when its proof fails, or when it has none and its piece is done.
  let proved (pieces : List Piece) (rule : Rule) : Bool :=
    !(named "fails-").contains rule.name &&
      ((named "proved-").contains rule.name || !pieces.any fun piece => piece.done && piece.rules.contains rule.name)
  return (input, proved)

def answer (line : String) : String :=
  match inputOf line with
  | none => "unreadable case"
  | some (input, proved) => match check input proved with
    | .passes => "passes"
    | .refuses => "refuses"
    | .stops => "stops"

def main : IO Unit := do
  let input ← IO.getStdin
  repeat
    let line ← input.getLine
    if line.isEmpty then break
    IO.println (answer line)
