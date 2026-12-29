/-!
R11: The book script of onboard refuses what it cannot check, and never passes it by default.

Covers "build" in skills/onboard/scripts/book.sh, whose checks "done" makes too. What a page may hold beside its
passages is given here as a list of faults, not worked out, and so are the lines that Git has of a file.
-/

/-- Lines of a file, or a commit on its own. -/
inductive Place
  | lines (path : String) (first last : Nat)
  | commit (name : String)
  deriving DecidableEq

def number (digits : List Char) : Option Nat :=
  if !digits.isEmpty && digits.all Char.isDigit
  then some (digits.foldl (fun sum digit => 10 * sum + (digit.toNat - '0'.toNat)) 0)
  else none

def isHex (c : Char) : Bool := c.isDigit || ('a' ≤ c && c ≤ 'f')

/-- Reads path:12, path:12-30 or commit:abc123. A path may hold a colon of its own. -/
def placeOf (text : String) : Option Place :=
  let (after, before) := text.toList.reverse.span (· != ':')
  let (after, before) := (after.reverse, (before.drop 1).reverse)
  if before = "commit".toList && !after.isEmpty && after.all isHex then some (.commit (String.ofList after))
  else
    let (first, rest) := after.span (· != '-')
    match before.isEmpty, number first, if rest.isEmpty then number first else number (rest.drop 1) with
    | false, some first, some last =>
      if 0 < first ∧ first ≤ last then some (.lines (String.ofList before) first last) else none
    | _, _, _ => none

/-- Code that a passage shows. -/
structure Quote where
  place : String
  /-- The text shown, or none for a quote that the script has to fill in. -/
  shown : Option (List String)

structure Passage where
  /-- The commit it was written from. -/
  commit : String
  sources : List String
  quotes : List Quote

structure Chapter where
  /-- What it holds beside its passages that a page may not. -/
  faults : List String
  passages : List Passage

/-- What Git answers. -/
structure Repository where
  /-- The lines of a file at a commit, or none when it is no file of text there. -/
  lines : String → String → Option (List String)
  has : String → Bool

structure Input where
  /-- The project's repository, or none when there is none, or it has no commit. -/
  repository : Option Repository
  /-- The chapters, or none when no book was started. -/
  chapters : Option (List Chapter)

inductive Verdict
  | passes
  | refuses
  | stops
  deriving DecidableEq

/-- The lines of a place, when it is one that Git has. -/
def Repository.text (git : Repository) (commit : String) : Place → Option (List String)
  | .commit _ => none
  | .lines path first last => match git.lines commit path with
    | none => none
    | some lines => if last ≤ lines.length then some ((lines.drop (first - 1)).take (last + 1 - first)) else none

def Repository.accepts (git : Repository) (commit source : String) : Bool :=
  match placeOf source with
  | none => false
  | some (.commit name) => git.has name
  | some place => (git.text commit place).isSome

/-- Lies the quoted place in one that the passage names as its source? -/
def covers (quoted : Place) (source : String) : Bool :=
  match quoted, placeOf source with
  | .lines path first last, some (.lines path' first' last') => path == path' && first' ≤ first && last ≤ last'
  | _, _ => false

def Repository.shows (git : Repository) (passage : Passage) (quote : Quote) : Bool :=
  match placeOf quote.place with
  | none => false
  | some place => passage.sources.any (covers place) &&
    match git.text passage.commit place, quote.shown with
    | none, _ => false
    | some _, none => true
    | some lines, some shown => shown == lines

def Chapter.sound (chapter : Chapter) (git : Repository) : Bool :=
  chapter.faults.isEmpty && !chapter.passages.isEmpty && chapter.passages.all fun passage =>
    !passage.sources.isEmpty && passage.sources.all (git.accepts passage.commit) && passage.quotes.all (git.shows passage)

def build (input : Input) : Verdict :=
  match input.repository, input.chapters with
  | some git, some (chapter :: rest) => if (chapter :: rest).all fun one => one.sound git then .passes else .refuses
  | _, _ => .stops

/-- The source can be checked: it is a commit the repository has, or lines that the file has at that commit. -/
def Repository.CanCheck (git : Repository) (commit source : String) : Prop :=
  (∃ name, placeOf source = some (.commit name) ∧ git.has name = true) ∨
  ∃ path first last lines, placeOf source = some (.lines path first last) ∧ git.lines commit path = some lines ∧
    1 ≤ first ∧ first ≤ last ∧ last ≤ lines.length

/-- The quote is true: a source of its passage covers it, and what it shows, if anything yet, is line for line what the
file has there. -/
def Repository.IsTrue (git : Repository) (passage : Passage) (quote : Quote) : Prop :=
  ∃ path first last lines, placeOf quote.place = some (.lines path first last) ∧
    git.lines passage.commit path = some lines ∧ 1 ≤ first ∧ first ≤ last ∧ last ≤ lines.length ∧
    (∃ source ∈ passage.sources, ∃ low high, placeOf source = some (.lines path low high) ∧ low ≤ first ∧ last ≤ high) ∧
    ∀ shown, quote.shown = some shown →
      shown.length = last + 1 - first ∧ ∀ at_ < shown.length, shown[at_]? = lines[first - 1 + at_]?

theorem placeOf_ordered {text path first last} (read : placeOf text = some (.lines path first last)) :
    1 ≤ first ∧ first ≤ last := by
  unfold placeOf at read
  simp only at read
  split at read
  · cases read
  · split at read
    · split at read
      · rename_i order; cases read; exact order
      · cases read
    · cases read

theorem accepts_iff (git : Repository) (commit source : String) :
    git.accepts commit source = true ↔ git.CanCheck commit source := by
  unfold Repository.accepts Repository.CanCheck
  cases read : placeOf source with
  | none => simp
  | some place =>
    cases place with
    | commit name => simp
    | lines path first last =>
      have order := placeOf_ordered read
      cases file : git.lines commit path with
      | none => simp [Repository.text, file]
      | some lines =>
        simp only [Repository.text, file, reduceCtorEq, Option.some.injEq, false_and, exists_false, false_or]
        constructor
        · intro h
          split at h
          · rename_i inside; exact ⟨path, first, last, lines, rfl, file, order.1, order.2, inside⟩
          · cases h
        · rintro ⟨_, _, _, _, h, file', _, _, inside⟩
          cases h
          rw [file] at file'
          cases file'
          simp [inside]

theorem same_lines (shown lines : List String) (first last : Nat) (order : 1 ≤ first ∧ first ≤ last)
    (inside : last ≤ lines.length) :
    shown = (lines.drop (first - 1)).take (last + 1 - first) ↔
      shown.length = last + 1 - first ∧ ∀ at_ < shown.length, shown[at_]? = lines[first - 1 + at_]? := by
  constructor
  · intro same
    have size : shown.length = last + 1 - first := by rw [same]; simp; omega
    refine ⟨size, fun at_ below => ?_⟩
    rw [same, List.getElem?_take_of_lt (by omega), List.getElem?_drop]
  · rintro ⟨size, each⟩
    apply List.ext_getElem?
    intro at_
    by_cases below : at_ < shown.length
    · rw [each at_ below, List.getElem?_take_of_lt (by omega), List.getElem?_drop]
    · rw [List.getElem?_eq_none (by omega), List.getElem?_eq_none (by simp; omega)]

theorem shows_iff (git : Repository) (passage : Passage) (quote : Quote) :
    git.shows passage quote = true ↔ git.IsTrue passage quote := by
  unfold Repository.shows Repository.IsTrue
  cases read : placeOf quote.place with
  | none => simp
  | some place =>
    cases place with
    | commit name => simp [Repository.text]
    | lines path first last =>
      have order := placeOf_ordered read
      have covered : passage.sources.any (covers (.lines path first last)) = true ↔
          ∃ source ∈ passage.sources, ∃ low high, placeOf source = some (.lines path low high) ∧
            low ≤ first ∧ last ≤ high := by
        simp only [List.any_eq_true]
        refine exists_congr fun source => and_congr_right fun _ => ?_
        unfold covers
        cases there : placeOf source with
        | none => simp
        | some one =>
          cases one with
          | commit name => simp
          | lines path' low high =>
            simp only [Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq, Option.some.injEq, Place.lines.injEq]
            constructor
            · rintro ⟨⟨rfl, a⟩, b⟩; exact ⟨low, high, ⟨rfl, rfl, rfl⟩, a, b⟩
            · rintro ⟨_, _, ⟨rfl, rfl, rfl⟩, a, b⟩; exact ⟨⟨rfl, a⟩, b⟩
      simp only [Bool.and_eq_true, covered]
      cases file : git.lines passage.commit path with
      | none => simp [Repository.text, file]
      | some lines =>
        by_cases inside : last ≤ lines.length
        · cases shown : quote.shown with
          | none =>
            simp only [Repository.text, file, inside, ite_true, and_true]
            constructor
            · exact fun a => ⟨path, first, last, lines, rfl, file, order.1, order.2, inside, a, fun _ h => by cases h⟩
            · rintro ⟨_, _, _, _, h, _, _, _, _, a, _⟩
              cases h
              exact a
          | some text =>
            simp only [Repository.text, file, inside, ite_true, beq_iff_eq, same_lines text lines first last order inside]
            constructor
            · rintro ⟨a, b⟩
              exact ⟨path, first, last, lines, rfl, file, order.1, order.2, inside, a, fun _ h => by cases h; exact b⟩
            · rintro ⟨_, _, _, _, h, file', _, _, _, a, b⟩
              cases h
              rw [file] at file'
              cases file'
              exact ⟨a, b _ rfl⟩
        · simp only [Repository.text, file, inside, ite_false, Bool.false_eq_true, and_false, false_iff]
          rintro ⟨_, _, _, _, h, file', _, _, inside', _⟩
          cases h
          rw [file] at file'
          cases file'
          exact inside inside'

theorem R11 (input : Input) :
    build input = .passes ↔ ∃ git chapters, input.repository = some git ∧ input.chapters = some chapters ∧
      chapters ≠ [] ∧ ∀ chapter ∈ chapters, chapter.faults = [] ∧ chapter.passages ≠ [] ∧
        ∀ passage ∈ chapter.passages, passage.sources ≠ [] ∧
          (∀ source ∈ passage.sources, git.CanCheck passage.commit source) ∧
          ∀ quote ∈ passage.quotes, git.IsTrue passage quote := by
  unfold build
  cases input.repository with
  | none => simp
  | some git =>
    cases input.chapters with
    | none => simp
    | some chapters =>
      cases chapters with
      | nil => simp
      | cons chapter rest =>
        have : (if (chapter :: rest).all fun one => one.sound git then Verdict.passes else .refuses) = .passes ↔
            ((chapter :: rest).all fun one => one.sound git) = true := by split <;> simp_all
        rw [this]
        simp only [List.all_eq_true, Chapter.sound, Bool.and_eq_true, List.isEmpty_iff, Bool.not_eq_true',
          List.isEmpty_eq_false_iff, accepts_iff, shows_iff, and_assoc]
        exact ⟨fun h => ⟨git, _, rfl, rfl, by simp, h⟩, fun ⟨_, _, a, b, _, h⟩ => by cases a; cases b; exact h⟩
