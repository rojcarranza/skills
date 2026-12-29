import Rules.R12

/-- Reads "=ab" as two lines that stay, "-c" as a removed one, "+d" as an added one, and "-c+d" as one put for another.
Each letter is a line. -/
def stepOf (text : String) : Option Step :=
  let lines (word : String) := word.toList.map (String.singleton ·)
  match text.toList.head? with
  | some '=' => some (.keep (lines (text.drop 1).toString))
  | some '+' => some (.swap [] (lines (text.drop 1).toString))
  | some '-' => match (text.drop 1).toString.splitOn "+" with
    | [old] => some (.swap (lines old) [])
    | [old, new] => some (.swap (lines old) (lines new))
    | _ => none
  | _ => none

/-- Reads "2-3 =ab.-c.=d": the lines the passage was written from, and what became of their file. -/
def sourceOf (text : String) : Option Source := do
  let [lines, file] := text.splitOn " " | none
  let [first, last] := lines.splitOn "-" | none
  let today ← match file with
    | "gone" | "never" => some Today.gone
    | "unshown" => some Today.unshown
    | _ => Today.steps <$> (file.splitOn ".").mapM stepOf
  return { today, first := ← first.toNat?, last := ← last.toNat? }

def passageOf (text : String) : Option (List Source) :=
  if text == "no source" then some [] else (text.splitOn " , ").mapM sourceOf

def commandOf : String → Option Command
  | "first-build" => some (.build true)
  | "build" => some (.build false)
  | "done" => some (.done true)
  | "done-without-update" => some (.done false)
  | _ => none

/-- Where the passage's lines are today, or that it is out of date. -/
def place (passage : List Source) : String :=
  let found := passage.filterMap fun source => source.found.map fun start =>
    s!"{start}-{start + Int.ofNat (source.last - source.first)}"
  if passage.isEmpty || found.length != passage.length then "out" else ",".intercalate found

def answer (line : String) : String :=
  match line.trimAscii.toString.splitOn " ; " with
  | [] => "unreadable case"
  | command :: passages => match commandOf command, passages.mapM passageOf with
    | some command, some book =>
      " ".intercalate ((if records command book then "recorded:" else "not recorded:") :: book.map place)
    | _, _ => "unreadable case"

def main : IO Unit := do
  let input ← IO.getStdin
  repeat
    let line ← input.getLine
    if line.isEmpty then break
    IO.println (answer line)
