# Upkeep

A check that still passes while it describes code that has changed looks like a proof and is none.
Do this when a change touches a listed rule, or when the person asks whether the checks are still true.

Edit only `proofs/`. Never weaken a rule, a spec or a case to make it pass.

## Steps

1. `check.sh changed` names each rule whose covered files differ from its Checked commit.
2. Run that rule's check as it is, before you change anything.
   Where `changed` says the repository does not have a rule's commit, as after a squash merge, a rebase or a shallow clone, run the check against the current code, read the covered files whole, and record a new commit.
3. Read every change to the covered files since that commit, and its commit message. Look also for moved code, and for new code that writes the same state: add its file to Covers.
4. Decide what each change means.
   - It alters nothing the check describes: leave the check.
   - The check no longer describes the code, such as one step that became two or a new path: update the spec, definitions or script from the code, not from the result.
   - The promise changed on purpose, and a document, a test or a commit message says so: ask the person to agree to the new sentence.
   - The promise may be broken: keep the rule.
5. Run it again. After a pass, break the code once more and see the check refuse it.
6. After a failure, replay it on the real code. If a step cannot happen there, the check is wrong. If every step can, it is a bug.

## Answer

Give each rule one of these:

| Answer | Means |
|---|---|
| **in sync** | No change alters what the check describes, and it passes |
| **updated** | The check now describes the new code, and it passes |
| **bug** | The check describes the code, and the code breaks the rule. Name the commit that did it |
| **blocked** | The check could not be updated or could not run. Say why |

A rule can be updated and have a bug.
Move Checked forward only for **in sync** and **updated**, and only when the covered files have no uncommitted change.
