# Proofs: TLA+ and Lean 4

The design lists the rules. `scripts/proofs.sh` runs their proofs on every pull request, and refuses a finished piece while one is missing, unfinished or failing.
It fetches Lean and the TLA+ tools itself. TLA+ needs Java 11 or newer.

Rules are checked side by side. So a rule's cases must not use a port, a file or a folder that another rule's cases use at the same time.
On your own computer a proof that passed is used again until something it reads changes. Its cases run every time. `sh scripts/proofs.sh --fresh` runs everything.

A tool that installs itself on first use breaks when several cases start that install at once, as on a fresh computer. So install it once in `proofs/setup.sh`. A project whose cases call `cargo` pins its Rust in `rust-toolchain.toml` and has this line there, run in the project's root (rustup 1.28 or newer):

```sh
rustup toolchain install
```

The pull request check runs `setup.sh` before the rules. `scripts/proofs.sh` does not, so on your own fresh computer run `sh proofs/setup.sh` once first.

| Tool | For | A pass means | It does not mean |
|---|---|---|---|
| TLA+ | State machines: orders of events, retries, restarts | No order of events breaks the rule, up to the size the config sets | Anything about larger sizes, or about your code |
| Lean 4 | Core logic, strict invariants, business rules | The rule holds for every input of the definitions in Lean | That the shipped program does the same |

So each proof is tied to the shipped code by a third file, in `proofs/cases/`.
Say it in these words. "Proved" is for Lean alone.

## Files

Copy `assets/proofs/` to `proofs/` and replace its two examples, R1 and R2.

| File | Holds |
|---|---|
| `lean-toolchain`, `lakefile.toml`, `.gitignore` | The pinned Lean version and its build. Keep them as they are. |
| `lake-manifest.json` | Written by the first run. Commit it. |
| `Rules/R1.lean` | The definitions, and `theorem R1` with the rule as its statement |
| `cases/R1.txt` | One case a line |
| `cases/R1.lean` | Imports `Rules.R1`, reads the cases, prints one answer a line |
| `cases/R1.sh` | Runs the shipped program on the same cases, one answer a line |
| `tla/Order.tla` | The spec, with the rule defined as `R2` |
| `tla/R2.cfg` | `\* Spec: Order.tla`, the sizes, and `INVARIANT R2` or `PROPERTY R2` |
| `tla/R2.broken.cfg` | The same with the step that keeps the rule left out, so TLC must refuse it |
| `cases/R2.sh` | Replays the order the broken setup prints on the shipped code, and exits 0 only if the code refuses it |
| `setup.sh` | Optional: installs what the shipped program needs on the check's computer |

One spec can serve several rules, each with its own two config files. Definitions that several Lean rules share go in a file such as `Rules/Money.lean`.

## A Lean rule

1. Write the definitions in the design's words. They are what the program must work out, not a copy of its code.
2. Write the theorem's statement from the plain sentence. It names your definitions, covers every input the sentence covers, and assumes nothing the sentence does not say.
3. Prove it. Start with `unfold`, `simp`, `omega`, `grind`, `split` and `induction`.
4. Break a definition on purpose, see Lean refuse the proof, and restore it.
5. Write the cases: every branch, both sides of each limit, zero, and the largest amounts. The two sides must give the same answer to each.
6. Have the shipped program answer through its own code. Never copy its logic into `R1.sh`.

These are refused, because each lets Lean accept a rule that nobody proved:
`sorry`, an `axiom` of your own, `native_decide`, `implemented_by`, `extern`, a kernel check switched off, and a statement that names none of your definitions.

A project that needs Mathlib adds it to `lakefile.toml` with a pinned `rev`.

## A TLA+ rule

1. Write the spec from the design: the actors, their events, and what each may do. Include what goes wrong, such as a message that comes late or twice, or a restart.
2. Define the rule under its own number: `R2 == shipped => paid`.
3. Give the smallest sizes that show the rule, such as two actors and two restarts, and write them in the config.
4. Put the step that keeps the rule behind a constant. `R2.cfg` turns it on and `R2.broken.cfg` turns it off.
5. Read the order TLC prints for the broken setup. Write a test of the shipped code that replays it, and call that from `cases/R2.sh`.

A spec that ends on purpose needs `CHECK_DEADLOCK FALSE` in both configs.
If TLC finds an order that breaks the design, change the design, not the rule.

## When a proof does not close

Say which rule, what you tried and where it stops. Then ask the owner to choose:

1. Change the design so the rule can be proved.
2. Change or drop the rule, in a pull request with documents alone.
3. Give the proof more time.

The piece stays open until one of these is done.

## What the check cannot tell

- Whether a rule says what the owner meant. Its summary on the pull request shows the plain sentence beside the formal one, for a person to compare.
- Whether the cases reach every difference between Lean and the program. They try the cases you wrote.
- Whether a replay really runs the shipped code. A reviewer reads `cases/*.sh`.

## Sources

- [Lean 4](https://lean-lang.org/), [Theorem Proving in Lean](https://lean-lang.org/theorem_proving_in_lean4/).
- [TLA+ and TLC](https://github.com/tlaplus/tlaplus), [Learn TLA+](https://learntla.com/).
- Lean proofs with the same cases run through the shipped Rust program: [cedar-spec](https://github.com/cedar-policy/cedar-spec).
- TLA+ specs that must fail on purpose, and orders replayed on real code: [etcd-io/raft](https://github.com/etcd-io/raft/tree/main/tla).
