/-!
R4: In a project that joined with code, a change to code whose rule has no proof yet is refused until the rule is proved.

Covers judge_joined and judge_covers in skills/new-project/scripts/plan-first.sh, with proofs.sh and the workflow in
assets/plan-first.yml, on a project whose plan is approved on the main branch. When a proof is complete is R3. Which
files a change touches is given here, as Git lists them. That a rule or a finished piece stays as it was is R2.
-/

/-- Does the path, in which a star stands for any text, read as the file's name? -/
def glob : List Char → List Char → Bool
  | [], [] => true
  | '*' :: path, [] => glob path []
  | '*' :: path, c :: name => glob path (c :: name) || glob ('*' :: path) name
  | p :: path, c :: name => p == c && glob path name
  | _, _ => false
termination_by path name => path.length + name.length

/-- A path under Covers is a file, a folder with all that is in it, or either with stars. -/
def names (path file : String) : Bool :=
  path == file || file.startsWith (if path.endsWith "/" then path else path ++ "/") || glob path.toList file.toList

/-- Files that are taken for planning. Every other file is code. -/
def isPlanning (file : String) : Bool :=
  if ["docs/", "proofs/", ".agents/skills/", ".claude/skills/"].any (file.startsWith ·) then true
  else if ["scripts/plan-first.sh", "scripts/proofs.sh", ".github/workflows/plan-first.yml", "skills-lock.json"].contains file
  then true
  else if file.toList.contains '/' then false
  else file.endsWith ".md" || file == "LICENSE" || file.startsWith "LICENSE." ||
    ["NOTICE", ".gitignore", ".gitattributes"].contains file

inductive Proof
  | missing
  | failing
  | complete
  deriving DecidableEq

/-- A rule in the change, with its paths on the main branch and those that the change gives it. -/
structure Rule where
  before : List String
  after : List String
  /-- A piece that names it is marked done. -/
  done : Bool
  proof : Proof

def coveredBy (paths : List String) (file : String) : Bool := paths.any (names · file)

/-- A pull request into a project that joined with code. -/
structure Change where
  rules : List Rule
  /-- The files there are with it. -/
  tree : List String
  /-- The files it adds, edits and removes. -/
  touched : List String

/-- The code that is there and that the rule covered, and no longer does. -/
def Rule.dropped (rule : Rule) (tree : List String) : List String :=
  tree.filter fun file => !isPlanning file && coveredBy rule.before file && !coveredBy rule.after file

/-- The proof is still owed, and the change touches code that it is about, by the old paths or the new. -/
def Rule.waits (rule : Rule) (touched : List String) : Bool :=
  !rule.done && touched.any fun file => !isPlanning file && (coveredBy rule.before file || coveredBy rule.after file)

/-- Each path matches some code, and a finished rule has a path. -/
def Rule.named (rule : Rule) (tree : List String) : Bool :=
  (rule.after.all fun path => tree.any fun file => !isPlanning file && names path file) && !(rule.done && rule.after.isEmpty)

def Rule.refused (rule : Rule) : Bool := rule.proof == .failing || (rule.done && rule.proof != .complete)

def accepts (change : Change) : Bool :=
  (change.touched.all isPlanning || change.rules.all fun rule =>
    (rule.dropped change.tree).isEmpty && !rule.waits change.touched) &&
  change.rules.all fun rule => rule.named change.tree && !rule.refused

theorem R4 (change : Change) (accepted : accepts change = true) :
    ∀ file ∈ change.touched, isPlanning file = false → ∀ rule ∈ change.rules,
      (∃ path ∈ rule.before ++ rule.after, names path file = true) → rule.done = true ∧ rule.proof = .complete := by
  intro file touched code rule there covered
  simp only [accepts, Bool.and_eq_true, Bool.or_eq_true, List.all_eq_true, Rule.refused] at accepted
  obtain ⟨judged, proofs⟩ := accepted
  have is_covered : (coveredBy rule.before file || coveredBy rule.after file) = true := by
    obtain ⟨path, among, fits⟩ := covered
    simp only [coveredBy, Bool.or_eq_true, List.any_eq_true]
    rcases List.mem_append.1 among with h | h
    · exact .inl ⟨path, h, fits⟩
    · exact .inr ⟨path, h, fits⟩
  have done : rule.done = true := by
    rcases judged with all | each
    · simp [all file touched] at code
    · have := (each rule there).2
      simp only [Rule.waits, Bool.not_eq_true', Bool.and_eq_false_iff, Bool.not_eq_false', List.any_eq_false] at this
      rcases this with h | h
      · exact h
      · exact absurd (by simp [code, is_covered]) (h file touched)
  refine ⟨done, ?_⟩
  have := (proofs rule there).2
  cases h : rule.proof <;> simp_all

/-- A change to code whose rule it proves is accepted, and so is one to code that no rule is about. -/
example : accepts ⟨[⟨["src"], ["src"], true, .complete⟩, ⟨["bin"], ["bin"], false, .missing⟩], ["src/a", "bin/b"], ["src/a"]⟩ = true := by
  decide +kernel
