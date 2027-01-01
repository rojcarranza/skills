import Rules.R1

def stateOf : String → Option (Option State)
  | "missing" => some none
  | "draft" => some (some .draft)
  | "approved" => some (some .approved)
  | _ => none

/-- Reads "approved" in docs/, "inside-draft" in docs/internal/, or "draft+inside-approved" in both. -/
def placedOf (text : String) : Option (Placed State) := do
  let parts := text.splitOn "+"
  let inside := parts.filter (·.startsWith "inside-")
  let docs := parts.filter (!·.startsWith "inside-")
  let one (found : List String) : Option (Option State) := match found with
    | [] => some none
    | [word] => stateOf word
    | _ => none
  return { docs := ← one docs, inside := ← one (inside.map fun word => (word.drop 7).toString) }

def documentsOf (text : String) : Option Documents := do
  let [size, vision, prd, design, plan] := text.splitOn " " | none
  return { small := size == "small", vision := ← stateOf vision, prd := ← placedOf prd, design := ← placedOf design, plan := ← placedOf plan }

def moved (document : Placed State) : Placed State := { docs := none, inside := document.read }

def settled (document : Placed State) : Placed State := if document.twice then moved document else document

def approvedIn (document : Placed State) : Placed State :=
  if document.inside.isSome then { docs := none, inside := some .approved } else { docs := some .approved, inside := none }

def Documents.each (documents : Documents) (change : Placed State → Placed State) : Documents :=
  { documents with prd := change documents.prd, design := change documents.design, plan := change documents.plan }

def allApproved (documents : Documents) : Documents :=
  { (if documents.small then documents else documents.each approvedIn) with vision := some .approved }

/-- Reads "what main has // what the change does with the documents // file ; file". -/
def changeOf (line : String) : Option Change := do
  let [began, how, files] := line.trimAscii.toString.splitOn " // " | none
  let began ← documentsOf began
  let brings ← match how with
    | "keeps" | "approved-since" => some began
    | "settles" => some (began.each settled)
    | "moves" => some (began.each moved)
    | "approves" => some (allApproved began)
    | _ => none
  return { began, now := if how == "approved-since" then allApproved began else began, brings, touched := files.splitOn " ; " }

/-- In these cases the check has one other question: a plan that names rules needs the design that lists them. -/
def others (change : Change) : Bool :=
  change.brings.alone || change.brings.plan.read.isNone || change.brings.design.read.isSome

def answer (line : String) : String :=
  match changeOf line with
  | none => "unreadable case"
  | some change => if accepts change (others change) then "accepted" else "refused"

def main : IO Unit := do
  let input ← IO.getStdin
  repeat
    let line ← input.getLine
    if line.isEmpty then break
    IO.println (answer line)
