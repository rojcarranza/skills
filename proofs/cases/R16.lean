import Rules.R16

/-- Reads "busy overlapped", then "exit ran began ended" for each copy, with "-" for a start the output does not name. -/
def copyOf : List String → Option Copy
  | [exit, ran, began, ended] => do
    let start ← if began == "-" then some none else began.toInt?.map some
    return { exit := ← exit.toInt?, ran := ← ran.toInt?, began := start, ended := ← ended.toInt? }
  | _ => none

def answer (line : String) : String :=
  let verdict : Option Bool := do
    let words := line.trimAscii.toString.splitOn " "
    let busy := words[0]? == some "1"
    let overlapped := words[1]? == some "1"
    let one ← copyOf ((words.drop 2).take 4)
    if words.length == 6 then return counts busy overlapped one none
    return counts busy overlapped one (some (← copyOf (words.drop 6)))
  match verdict with
  | some true => "counts"
  | some false => "does not count"
  | none => "unreadable case"

def main : IO Unit := do
  let input ← IO.getStdin
  repeat
    let line ← input.getLine
    if line.isEmpty then break
    IO.println (answer line)
