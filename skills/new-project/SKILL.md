---
name: new-project
description: Takes a new idea from first words to a planned, proved, built and released project, one approved stage at a time. Use when someone names a new project, app, tool or product idea, asks which stage a project is at, or asks to plan, design, build or release a project that has a VISION.md. Also use it when someone asks to bring a project that already has code under this process, so that it gets a vision, a PRD and proved rules like a new one. Use it before writing any code in such a project, even when they say to skip the planning.
license: MIT
---

# New project

Six stages: idea, PRD, design, build plan, build, release.
One stage is open at a time, and the project's owner approves each planning stage by merging its document.
No product code is written before the build plan is approved, and no piece is done before its rules are proved.

## Every time

1. Run `sh scripts/plan-first.sh status` in the project's folder. If the project has no copy yet, run the one in this skill's `scripts/` folder. It names the open stage.
2. Start your reply with that stage: "Stage 2 PRD: drafting" or "Stage 2 PRD: waiting for your approval".
3. Read the one file in `references/` for that stage.
4. Do that stage, then stop.

A project that had code before it was planned joins these stages later. If its owner asks for that, or its `VISION.md` has a `Joined:` line, read `references/existing-code.md` first. Where that page differs from this one, it holds.

## Stages

| Stage | Read | Writes |
|---|---|---|
| 1 Idea | `references/1-idea.md` | `VISION.md`, with `Size: small`, `medium` or `large` |
| 2 PRD | `references/2-prd.md` | `docs/PRD.md`, after a prototype or a spike |
| 3 Design | `references/3-design.md` and `references/proofs.md` | `docs/ARCHITECTURE.md` with its rules to prove, `docs/decisions/` |
| 4 Build plan | `references/4-build-plan.md` | `docs/BUILD-PLAN.md`, where each piece names the rules it touches |
| 5 Build | `references/5-build.md` and `references/proofs.md` | one pull request for each piece, with its proofs |
| 6 Release | `references/6-release.md` | a tag, user docs, `docs/retros/` |

A small idea has one planning document: `VISION.md`, with a "done when" list, its rules to prove and its pieces.
Each document starts from its template in `assets/`.

A project may keep the three documents under `docs/` in `docs/internal/` instead, as `prd.md`, `architecture.md` and `build-plan.md`, out of the way of people who only use it. Write to the place where the project has them, and never to both: the check refuses a document that is in two places. `VISION.md` stays at the top.
To move them, move them all in one pull request and keep every rule, piece and `Status:` line. An older copy of `scripts/plan-first.sh` knows only `docs/`, so first bring this skill's newer one to the main branch, in a pull request of its own.

## Rules for every stage

- Look up facts yourself. Ask the owner only for decisions, in numbered rounds, each question with the answer you recommend.
- Write `Status: draft` under the document's title. Mark each open point as `[NEEDS CLARIFICATION: question]` instead of guessing.
- Ask for approval only when no mark is left and a reader with a fresh context found no gap that blocks the next stage.
- To ask, set the line to `Status: approved <date>` in the change you put up. The owner's merge is the approval. Never merge it yourself.
- A yes in the chat is no approval of a document that is not merged yet. Say what waits for the merge.
- If asked to build early, write no code. Name the document that is missing or not approved, and offer a one-line document that skips the stage, for the owner to merge.
- Changing what the project does, or a rule, reopens the stage of that document: back to `Status: draft` while you work, a new approval date when you ask, and a pull request with documents alone.
- On a work project, or wherever the owner makes the commits, write the files and leave every commit, push and pull request to them.

## Rules for proofs

- A state machine is modelled in TLA+. Core logic, a strict invariant or a business rule is proved in Lean 4.
- Never call a piece done, finished or working before `sh scripts/proofs.sh` accepts each rule the piece names. Show its output, not a summary of it.
- When a proof does not close, say so and stop. Never weaken a rule, assume it, skip it or move it to a later piece.
- Only the owner drops or changes a rule, by merging a pull request with documents alone.
- Say what was shown and no more: Lean proves a rule for every input of the code written in Lean, TLA+ checks every order of events up to the size the config sets, and the cases tie either one to the program that ships.

## The check

`scripts/plan-first.sh` and `scripts/proofs.sh` go into the project with `assets/plan-first.yml` in stage 1 and run on every pull request.
They refuse product code before the build plan is approved, a rule changed beside code, a piece with no name, and a finished piece with a proof that is missing, unfinished or failing.
In a project that joined with code they refuse a change to code whose rule has no proof yet, in place of a change that finishes no piece.
Never edit them to get past a refusal: read what they say, and fix that.
