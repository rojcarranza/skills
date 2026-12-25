# The fallbacks

For a rule that TLA+, Lean or a run of the app does not fit, or that a proof did not close on.
List it with the tool `Test`, and write `proofs/cases/R4.sh` to run the check with the project's own test runner or prover. It exits 0 only when the rule held.

Use the first that applies.

## 1. A prover for the project's own language

Where a maintained prover reads the real code, such as Kani or Verus for Rust, CBMC or Frama-C for C, or CrossHair or Nagini for Python. It comes before a Lean copy of the same logic.

- State the rule as the prover's specification, and check it is not trivially true: an assumption that excludes every input proves nothing.
- Name every assumption the proof rests on.
- Pin the prover's version in `R4.sh`, and fail when it is missing.
- Say proved for all inputs only when the proof is complete for every input. A run with a bound says checked up to that bound.

## 2. A bounded check

Where the cases are few enough to run every one on the real code, such as every list up to 6 items or every pair of states.
Write a loop over all of them in the project's test runner. Name the bound.

## 3. A property test

Many generated inputs, each checked against the rule, on the real code.

- Work out the expected answer apart from the code under test: from the rule itself, from a simpler version that is plainly right, or from a round trip.
- Generate inputs shaped like real data, then widen to the edges: empty, zero, one, the largest, repeats, unusual characters.
- For a rule about order, generate sequences of actions and check the rule after each step.
- Keep a fixed seed and a count that runs fast. Report both.
- Turn each failure into a typed example beside it.

## In every case

`R4.sh` must fail when the runner finds no test. Some runners report success when a filter matches nothing.
Add no package to the project without asking; a seeded loop written by hand needs none.
