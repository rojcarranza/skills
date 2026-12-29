---
name: verify-code
description: Checks existing code against rules that must always hold, with TLA+, Lean 4 or a run of the real app, and never counts a check it has not seen fail. Use when someone asks to verify, prove or model check code, or when a change touches a rule listed in proofs/RULES.md.
license: MIT
---

# Verify code

A check only shows that the code keeps the rule you wrote.
So write the rule in plain words first, check it on the real code, and see the check fail before you believe it.

A project planned with the `new-project` skill keeps its rules in its design document. Use that skill there.

## Where things are

Everything goes in `proofs/` at the top of the Git repository.

| Path | Holds |
|---|---|
| `proofs/RULES.md` | Every rule: plain words, tool, covered files and the commit last checked |
| `proofs/Rules/`, `proofs/tla/` | Lean proofs and TLA+ specs |
| `proofs/cases/` | What ties each rule to the shipped code |
| `proofs/run/` | How to launch, health check and clean up the app |
| `proofs/evidence/` | What the last run saw. Never committed |

`assets/proofs/` holds an example of each. Copy its `.gitignore` and `.gitattributes` as they are, and only the other files the rules need.
Run the check from inside the project, with the path of this skill's folder:

```sh
sh <skill folder>/scripts/check.sh            # every rule
sh <skill folder>/scripts/check.sh R2         # one rule
sh <skill folder>/scripts/check.sh changed    # rules whose covered files changed
```

In PowerShell on Windows, `sh` is not found, and `bash` is WSL's. Use the `sh` of Git for Windows there, with the same arguments:

```powershell
& "$(git --exec-path)/../../../bin/sh.exe" "<skill folder>/scripts/check.sh" R2
```

Exit 0 means passed, 1 refused, 2 that the check could not judge. A rule passes only when the script says `ok` for it.

## Before the first file

1. Ask the person once per project: **may `proofs/` be committed here?** Write the answer in `proofs/RULES.md` as `Commit proofs/: yes` or `no`. If it says one of these already, do not ask again.
2. Where the answer is no, or there is none yet, add `proofs/` to the file that `git rev-parse --git-path info/exclude` names, so that nothing picks it up by accident. When the answer becomes yes, take that line out.
3. **Never commit, stage or push.** You write files; the person commits them.
4. Do not change product code unless the person asks. A broken rule is a finding, and you report it.

## Verify

1. **Choose the rules.** Take the ones the person named. Otherwise read the code for the promises where a bug costs most and tests reach least, such as money, permissions, retries, concurrency and state machines, and propose a few.
2. **Write each rule in one plain sentence** a user of the project would agree with, from what the person said and the project's documents, never from the code. Where they do not settle it, ask.
3. **Pick the tool** for each rule.

| Tool | For | Read | A pass means |
|---|---|---|---|
| `TLA+` | Orders of events: several actors, retries, restarts, state machines | `references/tla.md` | No order of events breaks the rule in the spec, up to its size, and the code refuses the order that breaks a weaker design |
| `Lean` | Logic that must hold for every input, such as money, limits and merges | `references/lean.md` | The rule is proved for the definitions in Lean, and they agree with the program on the cases |
| `Run` | What only the running app shows: wiring, endpoints, screens, files it writes | `references/runtime.md` | The app did it right in this one run |
| `Test` | The fallbacks: a prover for the project's own language, a bounded check, a property test | `references/other-methods.md` | What that method says, and no more |

4. **Add the rule to `proofs/RULES.md`**, with `-` as Checked. Covers holds paths or patterns, with commas between them.
5. **Write the check** as the tool's page says.
6. **See it fail.** Break the rule in the real code on purpose, such as a flipped comparison, a removed check or two swapped steps. Run the check and see it refuse. Restore the code, and confirm with `git diff` that only your break is gone. If the person has uncommitted changes in that file, break a copy of the repository instead. A check you have not seen fail is too weak: widen it or claim less.
7. **Run it on the code as it is.** If the code breaks the rule, keep the rule and the check as they are and report the bug. Never weaken a rule, a spec or a case to make it pass.
8. **Record the commit.** If the rule passed and its covered files have no uncommitted change, write `git rev-parse --short HEAD` in Checked. Otherwise leave it.

## When a change touches a rule

Run `check.sh changed` before you call a change done. For each rule it names, read `references/upkeep.md`.

## Report

For each rule, in the person's words:

- the rule, the tool and the result;
- what was covered, such as the number of cases or the size of the spec;
- the break you made and what the check said;
- for a bug, the steps that lead to it, in the code's own words, and the harm;
- what is not covered.

Say **proved** only for a Lean proof or a prover's proof, and say of what: a Lean proof is about the definitions in Lean, not the program. Say checked, or passed, for everything else.

## Optional extra

[statechart](https://github.com/cursor/plugins/tree/main/pstack/skills/statechart) from pstack draws a TLA+ spec or a Lean proof as a chart, with the shortest path to each bug. It is a skill of its own, with its own requirements, and none of this needs it. Its Lean charts accept only the Lean version it names, which differs from the one pinned here.

## Sources

Adapted from Lauren Tan's [pstack](https://github.com/cursor/plugins/tree/3f7f415a493a0d5d42c8a178469f0146e8e7f6a1/pstack) skills, the formal verification runbook of Infinitary, and the proof check of `new-project`. See `LICENSE`.
