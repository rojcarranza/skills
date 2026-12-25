# Logic for every input: Lean 4

For pure logic that must hold for every input or every size: money, limits, permissions, merging, ordering.
Where a maintained prover reads the project's own language and real code, use it instead (`other-methods.md`).

The check installs Lean into `~/.cache/verify-code` the first time, unless `lake` is already there: about 660 MB to download and 3.3 GB on disk. Say so to the person before the first run.
It has no download for Windows itself. Use WSL there, or install [elan](https://github.com/leanprover/elan).

## Files

Copy `assets/proofs/lean-toolchain` and `lakefile.toml` as they are. The first run writes `lake-manifest.json`, which belongs with them.

| File | Holds |
|---|---|
| `proofs/Rules/R1.lean` | The definitions, and `theorem R1` with the rule as its statement |
| `proofs/cases/R1.txt` | One case a line |
| `proofs/cases/R1.lean` | Imports `Rules.R1`, reads the cases, prints one answer a line |
| `proofs/cases/R1.sh` | Runs the shipped program on the same cases, one answer a line |

## Write it

1. Write the definitions from the rule and the documents. They say what the program must work out.
2. Write the theorem's statement from the plain sentence. It names your definitions, covers every input the sentence covers, and assumes nothing the sentence does not say.
3. Show with an `example` that its assumptions can be met, so it is not true of nothing.
4. Prove it. Start with `unfold`, `simp`, `omega`, `grind`, `split` and `induction`.

These are refused, because each lets Lean accept a rule nobody proved: `sorry`, an `axiom` of your own, `native_decide`, `implemented_by`, `extern`, a kernel check switched off, and a statement that names none of your definitions.

A project that needs Mathlib adds it to `proofs/lakefile.toml` with a pinned `rev`.

## Tie it to the code

A Lean proof is about the Lean definitions. The cases are what connect it to the program.

- Cover every branch, both sides of each limit, zero, the largest values, and inputs like the project's real data.
- Have the shipped program answer through its own code. Never copy its logic into `R1.sh`.
- Break it twice: the rule in the Lean definitions, so the proof is refused, and the rule in the program, so a case differs.

A case where Lean and the program differ is a finding. Decide from the rule which one is wrong. If the program is wrong, report it and keep the case.

## When the proof does not close

Say which rule, what you tried and where it stops. Then use the next method that applies, in `other-methods.md`, list the rule as `Test`, and say that it is not proved. If the person asked for a proof, ask them before you do.
