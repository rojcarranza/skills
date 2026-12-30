import Lean.Data.Json
import Rules.R9

open Lean (Json)

instance : Inhabited Value := ⟨.other⟩

partial def valueOf : Json → Value
  | .obj fields => .object (fields.toList.map fun (name, value) => (name, valueOf value))
  | .str words => .text words
  | .num number =>
    let ones := 10 ^ number.exponent
    if 0 ≤ number.mantissa ∧ number.mantissa % ones = 0 then .count (number.mantissa / ones).toNat else .other
  | _ => .other

/-- Reads "names of the cases | text of the record". The text <words of NAME> in a record stands for the
hash of the words of that case as they are now, and
what the shipped side writes for "(no file)" and the like is no JSON either. -/
def inputOf (line : String) : Input :=
  let parts := line.splitOn " | "
  let names := parts.headD ""
  { cases := (if names == "(none)" then [] else names.splitOn " ").map fun name => (name, s!"<words of {name}>")
    file := (Json.parse (" | ".intercalate (parts.drop 1))).toOption.map valueOf }

def answer (line : String) : String :=
  match check (inputOf line) with
  | .passes => "passes"
  | .refuses => "refuses"

def main : IO Unit := do
  let input ← IO.getStdin
  repeat
    let line ← input.getLine
    if line.isEmpty then break
    IO.println (answer line.trimAsciiEnd.toString)
