import Rules.R1

/-- Reads "paid refunded asked" from each line and prints the refund. -/
def answer (line : String) : String :=
  match (line.trimAscii.toString.splitOn " ").map String.toNat? with
  | [some paid, some refunded, some asked] => toString (refund paid refunded asked)
  | _ => "unreadable case"

def main : IO Unit := do
  let input ← IO.getStdin
  repeat
    let line ← input.getLine
    if line.isEmpty then break
    IO.println (answer line)
