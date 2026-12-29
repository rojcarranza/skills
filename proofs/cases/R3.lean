import Rules.R3

deriving instance Repr for Part

def Part.name (part : Part) : String := ((reprStr part).splitOn ".").getLast!

def Tool.parts (tool : Tool) : List Part := tool.design ++ tool.tie

/-- Reads "tool part=state ...", the rule of this number. A part that is not named succeeds. -/
def ruleOf (number : Nat) (text : String) : Option Rule := do
  let words := text.splitOn " "
  let tool ← match words.head? with | some "lean" => some Tool.lean | some "tla" => some .tla | _ => none
  let states ← (words.drop 1).mapM fun word => do
    let [name, state] := word.splitOn "=" | none
    guard (tool.parts.any (·.name == name))
    let state ← match state with | "missing" => some State.missing | "failed" => some State.failed | _ => none
    return (name, state)
  return { name := s!"R{number}", tool, state := fun part => (states.lookup part.name).getD .succeeded }

/-- Reads "done R1 R2" or "open R1", and "open none" for a piece without a rule. -/
def pieceOf (text : String) : Option Piece :=
  match text.splitOn " " with
  | "done" :: rules => some { done := true, rules := rules.filter (· != "none") }
  | "open" :: rules => some { done := false, rules := rules.filter (· != "none") }
  | _ => none

def answer (line : String) : String :=
  match line.trimAscii.toString.splitOn " // " with
  | [rules, pieces] =>
    match (((rules.splitOn " ; ").zipIdx 1).mapM fun (text, number) => ruleOf number text), (pieces.splitOn " ; ").mapM pieceOf with
    | some rules, some pieces => if accepts rules pieces then "accepted" else "refused"
    | _, _ => "unreadable case"
  | _ => "unreadable case"

def main : IO Unit := do
  let input ← IO.getStdin
  repeat
    let line ← input.getLine
    if line.isEmpty then break
    IO.println (answer line)
