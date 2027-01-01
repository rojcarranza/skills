import Rules.R2

def ruleOf (text : String) : Option Rule :=
  match text.splitOn " " with
  | name :: tool :: words => some { name, tool, words := " ".intercalate words }
  | _ => none

/-- Reads "docs ; R1 Lean It adds up." with the place first. A small idea lists its rules in its vision, its one place. -/
def designOf (text : String) : Option (Placed (List Rule)) := do
  let place :: rules := text.splitOn " ; " | none
  let rules ← (rules.filter (· != "no rule")).mapM ruleOf
  match place with
  | "docs" | "vision" => some { docs := some rules, inside := none }
  | "inside" => some { docs := none, inside := some rules }
  | "both" => some { docs := some rules, inside := some rules }
  | _ => none

/-- Reads "the design on main // the design with the change // file ; file". -/
def answer (line : String) : String :=
  match line.trimAscii.toString.splitOn " // " with
  | [before, after, files] => match designOf before, designOf after with
    | some before, some after => if accepts { before, after, touched := files.splitOn " ; " } true then "accepted" else "refused"
    | _, _ => "unreadable case"
  | _ => "unreadable case"

def main : IO Unit := do
  let input ← IO.getStdin
  repeat
    let line ← input.getLine
    if line.isEmpty then break
    IO.println (answer line)
