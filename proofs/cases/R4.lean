import Rules.R4

def pathsOf (text : String) : List String := if text == "none" then [] else text.splitOn ", "

/-- Reads "open src/a.py" or "done complete src/a.py => src/b.py": how the rule's piece ends, its proof, and its paths,
with the new ones where the change gives it others. -/
def ruleOf (text : String) : Option Rule := do
  let words := text.splitOn " "
  let done ← match words.head? with | some "open" => some false | some "done" | some "done-before" => some true | _ => none
  let proof : Proof := match words[1]? with | some "complete" => Proof.complete | some "failing" => .failing | _ => .missing
  let paths := " ".intercalate (words.drop (match proof with | .missing => 1 | _ => 2))
  match paths.splitOn " => " with
  | [same] => some { before := pathsOf same, after := pathsOf same, done, proof }
  | [before, after] => some { before := pathsOf before, after := pathsOf after, done, proof }
  | _ => none

def answer (line : String) : String :=
  match line.trimAscii.toString.splitOn " // " with
  | [rules, files] =>
    let files := (files.splitOn " ; ").map fun file => (file.splitOn " ").toArray
    let name (file : Array String) := " ".intercalate file.pop.toList
    match (rules.splitOn " ; ").mapM ruleOf with
    | none => "unreadable case"
    | some rules =>
      let tree := (files.filter (·.back! != "removed")).map name
      let touched := (files.filter (·.back! != "kept")).map name
      if accepts { rules, tree, touched } then "accepted" else "refused"
  | _ => "unreadable case"

def main : IO Unit := do
  let input ← IO.getStdin
  repeat
    let line ← input.getLine
    if line.isEmpty then break
    IO.println (answer line)
