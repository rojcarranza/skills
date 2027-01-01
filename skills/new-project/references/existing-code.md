# A project that already has code

It joins through the same stages: idea, PRD, design, build plan.
Fill only the ones that are missing or no longer match the code. The check goes in with the last document, so the owner's fixes and features go on all the while.
A project with planning documents and no code yet does not join. It goes on as a new project, at the stage `status` names.

While it joins, stages 1 to 4 write the documents, and three things differ: the order they are approved in, the check, and what follows. This page says how.

## Join

1. **Read what is there** before you ask or write anything: the README, documents, code, tests, checks, specs, and the merged changes of the last months. Write down which document or file shows each fact.
2. **Set the size** from the table in `1-idea.md`. A small project gets `VISION.md` alone, and no PRD.
3. **Fill the stages.** Read the file of each stage you fill.
   - A document that exists and still matches the code keeps its words. Give it the name the check reads, such as `docs/PRD.md` or `docs/internal/prd.md`, and its `Status:` line. If it has to move there from a folder other than `docs/`, move it in a change of its own, merged before the one that adds the check: the check counts the old file as code.
   - Where it no longer matches, correct it, and list for the owner what you changed.
   - Where it is missing, write what the project does today. Mark what only the owner knows as `[NEEDS CLARIFICATION: question]`, and ask it. Leave out the prototype round: the project itself is one.
4. **Add the day** to `VISION.md`, on a line of its own under `Size:`, such as `Joined: 2026-12-27`.
5. **List the rules** that must always hold, as `3-design.md` says, from the PRD and the owner's words. Where the code breaks a rule, you found a bug, below. Never reword the rule to fit the code.
6. **Name the code of each rule** in a column `Covers`, below.
7. **Write the pieces**, below.
8. **Add the check** in the change that brings the last document, as `1-idea.md` says under "Add the check". Never add it earlier: it would refuse every fix until all documents are merged.
9. Run `sh scripts/plan-first.sh guard origin/main` and `sh scripts/proofs.sh`, ask for approval, then stop.

One change may bring all the documents, so the owner approves them with one merge. It holds documents, `proofs/` and the check alone. Any other file that has to change, such as a script, changes in a merge before it.
A branch that was open before that merge has to be brought up to date with the main branch. The check says so.

## A bug you find

Joining changes no product code. The owner's yes to joining is no yes to a fix, not even a small one on a branch of its own.

1. Leave the code as it is, on every branch. Try a fix only in a temporary copy, below.
2. Tell the owner what you ran, what came out, what should have come out, and which rule that breaks.
3. Offer the fix, and write it only after their yes:
   - In the piece that proves the rule. Name the fix there, such as "Refund in cents, and prove R1". The owner's merge of that page is the yes.
   - In a change of its own, for a bug that cannot wait or breaks no rule. Once the owner asks for it, it merges before the change that adds the check, which holds back code whose rule has no proof yet.

### A temporary copy

Run this as it stands, in the project's folder. It copies what is committed, and prints where the copy is:

```sh
copy=$(mktemp -d "${TMPDIR:-/tmp}/trial.XXXXXX") && git clone -q . "$copy" && echo "$copy"
```

- `mktemp` needs that path. Claude Code's sandbox on a Mac refuses a plain `mktemp -d`, and what follows can then run in the owner's project.
- If the command fails, try no fix. Tell the owner about the bug, and that the copy could not be made.
- Start each later command of the trial with `cd "<the printed path>" &&`. A new command may start in the owner's project again.

## Covers

| Rule | In plain words | Tool | Covers |
|---|---|---|---|
| R1 | A customer never gets back more than they paid. | Lean | `src/refund.py` |
| R2 | An order ships only after it is paid. | TLA+ | `src/ship/`, `src/orders/*.py` |

Name every file whose change could break the rule: files, folders, or paths with `*`, with commas between them.
A path that matches no code file is refused, also in the joining change itself. Documents and `proofs/` are no code.
Write `none` for a rule whose code does not exist yet, and name the code in the piece that builds it.

## Pieces

| Done | # | Piece | Needs | Rules | Check | Done when |
|---|---|---|---|---|---|---|
| [x] | 1 | The code as it was | - | none | the project's tests | it joined |
| [ ] | 2 | Prove R1 | 1 | R1 | `sh scripts/proofs.sh R1` | the check passes |
| [ ] | 3 | Prove R2 | 1 | R2 | `sh scripts/proofs.sh R2` | the check passes |

Piece 1 is finished and names only rules that `proofs.sh` already accepts.
Each other rule gets one open piece of its own, so a fix waits for one proof and no more.
When `proofs.sh` refuses a rule that piece 1 names, also because a tool could not be fetched, move that rule to an open piece of its own. Piece 1 stays marked `[x]`.

## A spec the project already has

A TLA+ spec that this check does not run yet leaves its rule unproved, so the rule gets an open piece.
In that piece:

1. Move the spec into `proofs/tla/`. Never copy it: two copies drift apart.
2. Point the script or workflow that ran it at the new place. Its extra setups go along.
3. Add what `proofs.md` asks: the rule under its own number, the two configs, and the replay on the shipped code.

To have the rule proved on the day the project joins, split these steps over two changes:

- **Before the joining change**, in a change of its own that is merged first: steps 1 and 2, and any new test the replay calls. `guard` refuses a changed script or test in the joining change, even a script that only follows the moved spec.
- **In the joining change**: step 3. Piece 1 names the rule.

## After it joined

- A fix or a feature needs no piece. It merges as before, and every proof the project has runs again.
- A change that touches code whose rule has no proof yet waits for that proof. Finish the rule's piece in the same change, or merge the piece first. `status` lists that code.
- If a fix cannot wait, the owner can let it through: a pull request with documents alone takes the file off the rule's `Covers`, or writes `none` there, and the rule's piece puts it back. Say what that costs, and never do it unasked.
- Where a change makes a document untrue, correct the document in the same change. A changed rule still needs a pull request with documents alone.
- A new rule gets a piece like any other.

GitHub stops a merge on a failed check only where the repository requires it. Where it cannot, such as in a private repository of a free account, run both scripts in the project's push hook as well.

## Sources

- Documents the change at hand, not the whole codebase, with existing PRDs and TLA+ models as its source: [OpenSpec](https://github.com/Fission-AI/OpenSpec).
- Only rules that are already true or agreed: [spec-kit](https://github.com/github/spec-kit).
- Reading the existing documents and code first: [BMAD-METHOD](https://github.com/bmad-code-org/BMAD-METHOD).
- Listing what is still wrong today, and holding new changes to the rule: the [baseline of PHPStan](https://phpstan.org/user-guide/baseline).
- A spec added to code that already ships, and tied to it: [etcd-io/raft](https://github.com/etcd-io/raft/tree/main/tla).
