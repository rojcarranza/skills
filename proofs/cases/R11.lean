import Rules.R11

def letters (text : String) : List String := text.toList.map (String.singleton ·)

/-- The project of every case: a commit called aaaaaaa, and the last one, which a page calls new. A letter is a line. -/
def git : Repository where
  has name := name == "aaaaaaa"
  lines
    | "aaaaaaa", "a.txt" => some (letters "abc")
    | "new", "a.txt" => some (letters "axcd")
    | "new", "b.txt" => some (letters "e<&f")
    | "new", "part: two.txt" => some (letters "gh")
    | _, _ => none

/-- Reads "a.txt:1-2=ab" as a quote that shows two lines, and "a.txt:1-2" as one to fill in. -/
def quoteOf (text : String) : Quote :=
  match text.splitOn "=" with
  | [place, shown] => { place, shown := some (letters shown) }
  | _ => { place := text, shown := none }

/-- Reads "commit source, source > quote > quote". -/
def passageOf (text : String) : Passage :=
  let parts := text.splitOn " > "
  let words := (parts.headD "").splitOn " "
  let sources := (" ".intercalate (words.drop 1)).splitOn ", "
  { commit := words.headD "", sources := sources.filter (· != ""), quotes := (parts.drop 1).map quoteOf }

/-- Reads the parts of a chapter: "with ..." names a fault, and each other part is a passage. -/
def chapterOf (text : String) : Chapter :=
  let parts := (text.splitOn " ; ").filter (· != "nothing")
  { faults := parts.filter (·.startsWith "with "), passages := (parts.filter (!·.startsWith "with ")).map passageOf }

def inputOf : String → Input
  | "no repository" | "no commit" => { repository := none, chapters := some [] }
  | "no book" => { repository := some git, chapters := none }
  | "no chapter" => { repository := some git, chapters := some [] }
  | text => { repository := some git, chapters := some ((text.splitOn " || ").map chapterOf) }

def answer (line : String) : String :=
  match build (inputOf line.trimAscii.toString) with
  | .passes => "passes"
  | .refuses => "refuses"
  | .stops => "stops"

def main : IO Unit := do
  let input ← IO.getStdin
  repeat
    let line ← input.getLine
    if line.isEmpty then break
    IO.println (answer line)
