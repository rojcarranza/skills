import Rules.R5

def copyOf (words : List String) (name : String) : Copy :=
  if words.contains s!"{name}-says-yes" then .says true else if words.contains s!"{name}-says-no" then .says false else .shipped

/-- Reads "what the main branch has // what the pull request brings". -/
def answer (line : String) : String :=
  match (line.trimAscii.toString.splitOn " // ").map (·.splitOn " ") with
  | [main, brings] =>
    let base : Base := {
      plan := if main.contains "approved" then .approved else if main.contains "approved-since" then .since else .draft
      joined := main.contains "joined"
      stages := !main.contains "no-plan-first", proofs := !main.contains "no-proofs"
    }
    let change : Change := {
      code := brings.contains "code", owedCode := brings.contains "owed-code"
      finishes := brings.contains "finishes", claims := brings.contains "claims"
      approves := brings.contains "approves", joins := brings.contains "joins"
      stages := copyOf brings "plan-first", proofs := copyOf brings "proofs"
    }
    if accepts base change then "accepted" else "refused"
  | _ => "unreadable case"

def main : IO Unit := do
  let input ← IO.getStdin
  repeat
    let line ← input.getLine
    if line.isEmpty then break
    IO.println (answer line)
