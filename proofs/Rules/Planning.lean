/-!
What R1, R2 and R4 share: which files are planning, and where a project keeps a planning document.
-/

/-- Files that are taken for planning. Every other file is code. -/
def isPlanning (file : String) : Bool :=
  if ["docs/", "proofs/", ".agents/skills/", ".claude/skills/"].any (file.startsWith ·) then true
  else if ["scripts/plan-first.sh", "scripts/proofs.sh", ".github/workflows/plan-first.yml", "skills-lock.json"].contains file
  then true
  else if file.toList.contains '/' then false
  else file.endsWith ".md" || file == "LICENSE" || file.startsWith "LICENSE." ||
    ["NOTICE", ".gitignore", ".gitattributes"].contains file

/-- A document that a project keeps in docs/ or in docs/internal/, with what each place holds. -/
structure Placed (α : Type) where
  docs : Option α
  inside : Option α

/-- The one in docs/internal/ counts where it is there. -/
def Placed.read {α : Type} (document : Placed α) : Option α := document.inside <|> document.docs

/-- Nobody can tell which of two copies counts. -/
def Placed.twice {α : Type} (document : Placed α) : Bool := document.docs.isSome && document.inside.isSome
