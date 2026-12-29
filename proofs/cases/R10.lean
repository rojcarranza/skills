import Rules.R10

deriving instance Repr for Part

def Part.name (part : Part) : String := ((reprStr part).splitOn ".").getLast!

def parts : List Part := Tool.lean.needs ++ Tool.tla.needs ++ (Tool.run true).needs

def toolOf : String → Option Tool
  | "lean" => some .lean
  | "tla" => some .tla
  | "run" => some (.run false)
  | "launched" => some (.run true)
  | "test" => some .test
  | _ => none

/-- Reads "tool part=state ... unread". A part that is not named succeeds. -/
def ruleOf (text : String) : Option Rule := do
  let words := text.splitOn " "
  let tool ← toolOf (← words.head?)
  let states ← (words.drop 1).filter (· != "unread") |>.mapM fun word => do
    let [name, state] := word.splitOn "=" | none
    guard (parts.any (·.name == name))
    let state ← match state with | "missing" => some State.missing | "failed" => some State.failed | _ => none
    return (name, state)
  return { tool, unread := words.contains "unread", state := fun part => (states.lookup part.name).getD .succeeded }

def answer (line : String) : String :=
  let line := line.trimAscii.toString
  match (if line == "none" then some [] else (line.splitOn " ; ").mapM ruleOf) with
  | none => "unreadable case"
  | some rules =>
    let each := rules.map fun rule => if rule.ok then "ok" else "REFUSED"
    " ".intercalate (each ++ ["->", if passes rules then "passes" else "does not pass"])

def main : IO Unit := do
  let input ← IO.getStdin
  repeat
    let line ← input.getLine
    if line.isEmpty then break
    IO.println (answer line)
