# Vision

Status: approved 2026-12-27
Size: small
Joined: 2026-12-27

Skills that any coding agent can install: `new-project` plans a project and proves its rules before it calls a piece done, `sb` plans one change with you and your team before it builds it, `verify-code` checks rules in code that already exists, `onboard` writes a book about a repository that you can question, and `repeat-tests` repeats a test on a busy computer beside a second copy of itself.

## Done when

- [x] Each skill installs alone with `npx skills add`.
- [x] Every pull request runs the tests on Linux and macOS.
- [x] A change to the words of a skill or command has a committed record of agent runs that passed.

## Rules to prove

| Rule | In plain words | Tool | Covers |
|---|---|---|---|
| R1 | A new project's change with product code is refused until its planning documents are approved on the main branch. | Lean | `skills/new-project/scripts/plan-first.sh`, `skills/new-project/assets/plan-first.yml` |
| R2 | A rule to prove is changed or dropped only by a pull request that holds no product code. | Lean | `skills/new-project/scripts/plan-first.sh`, `skills/new-project/assets/plan-first.yml` |
| R3 | A piece is not accepted as done while one of its rules has a proof that is missing, unfinished or failing. | Lean | `skills/new-project/scripts/proofs.sh`, `skills/new-project/scripts/plan-first.sh`, `skills/new-project/assets/plan-first.yml` |
| R4 | In a project that joined with code, a change to code whose rule has no proof yet is refused until the rule is proved. | Lean | `skills/new-project/scripts/plan-first.sh`, `skills/new-project/scripts/proofs.sh`, `skills/new-project/assets/plan-first.yml` |
| R5 | Once the main branch has the check, a pull request cannot free itself from it with its own approvals, its own `Joined:` line or its own copy of the check scripts. | Lean | `skills/new-project/scripts/plan-first.sh`, `skills/new-project/scripts/proofs.sh`, `skills/new-project/assets/plan-first.yml` |
| R6 | The stage check of `new-project` refuses when it cannot read its input, and never passes by default. | Lean | `skills/new-project/scripts/plan-first.sh` |
| R7 | The proof check of `new-project` refuses when it cannot read its input, and never passes by default. | Lean | `skills/new-project/scripts/proofs.sh`, `skills/new-project/scripts/plan-first.sh` |
| R8 | The check of `verify-code` refuses when it cannot read its input, and never passes by default. | Lean | `skills/verify-code/scripts/check.sh` |
| R9 | The check of the record of agent runs refuses when it cannot read its input, and never passes by default. | Lean | `evals/run.py`, `tests/test_evals.py` |
| R10 | The check of `verify-code` passes a rule only when the rule's check is there and succeeds. | Lean | `skills/verify-code/scripts/check.sh` |
| R11 | The book script of `onboard` refuses what it cannot check, and never passes it by default. | Lean | `skills/onboard/scripts/book.sh` |
| R12 | The book of `onboard` is not recorded as current while a passage is out of date. | Lean | `skills/onboard/scripts/book.sh` |
| R13 | A saved proof is used only when a proof of the same files, tools, settings and script, in the same clone of the project, ran to its end and passed. | TLA+ | `skills/new-project/scripts/proofs.sh` |
| R14 | Once the repeat script has ended, none of the programs it started is running. | TLA+ | `skills/repeat-tests/scripts/repeat.py` |
| R15 | When one of the repeat script's two processes is killed, every program the script started still ends. | TLA+ | `skills/repeat-tests/scripts/repeat.py` |
| R16 | A round of the repeat script counts only when tests ran and passed in each copy and the tests of the two copies ran at the same time, or with the command alone when other work keeps the computer at least half busy and a round has already counted beside a second copy. | Lean | `skills/repeat-tests/scripts/repeat.py` |

## Pieces

| Done | # | Piece | Needs | Rules | Check | Done when |
|---|---|---|---|---|---|---|
| [x] | 1 | The code as it was | - | none | `python3 -m unittest discover -s tests` | it joined |
| [x] | 2 | Prove R1 | 1 | R1 | `sh scripts/proofs.sh R1` | the check passes |
| [x] | 3 | Prove R2 | 1 | R2 | `sh scripts/proofs.sh R2` | the check passes |
| [x] | 4 | Prove R3 | 1 | R3 | `sh scripts/proofs.sh R3` | the check passes |
| [x] | 5 | Prove R4 | 1 | R4 | `sh scripts/proofs.sh R4` | the check passes |
| [x] | 6 | Prove R5 | 1 | R5 | `sh scripts/proofs.sh R5` | the check passes |
| [x] | 7 | Prove R6 | 1 | R6 | `sh scripts/proofs.sh R6` | the check passes |
| [x] | 8 | Prove R7 | 1 | R7 | `sh scripts/proofs.sh R7` | the check passes |
| [x] | 9 | Prove R8 | 1 | R8 | `sh scripts/proofs.sh R8` | the check passes |
| [x] | 10 | Prove R9 | 1 | R9 | `sh scripts/proofs.sh R9` | the check passes |
| [x] | 11 | Prove R10 | 1 | R10 | `sh scripts/proofs.sh R10` | the check passes |
| [x] | 12 | Prove R11 | 1 | R11 | `sh scripts/proofs.sh R11` | the check passes |
| [x] | 13 | Prove R12 | 1 | R12 | `sh scripts/proofs.sh R12` | the check passes |
| [x] | 14 | Prove R13, from `proofs/tla/SavedProofs.tla` | 1 | R13 | `sh scripts/proofs.sh R13` | the check passes |
| [x] | 15 | Repeat a test, and prove R14, R15 and R16 | 1 | R14, R15, R16 | `sh scripts/proofs.sh R14 R15 R16` | the check passes |
