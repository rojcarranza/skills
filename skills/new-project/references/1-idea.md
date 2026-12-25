# Stage 1: idea

Writes `VISION.md` from `assets/VISION.md`.
It decides whether the project is worth building at all, for whom, and what it will always refuse.
This stage is never skipped: a weekend tool gets ten lines.

## Steps

1. Interview the owner in numbered rounds until you could write the page: one real story of the problem, the people who have it, why now, how much time it is worth, principles, things it will never do, and the sign that it worked. Give each question the answer you recommend.
2. Look up how others solve it. Name three existing ways and what each one misses.
3. Set the size.
4. Write the page. End it with your recommendation: go, reshape or stop.
5. Add the check, below.
6. Ask for approval, then stop.

| Size | Example | Planning documents |
|---|---|---|
| `small` | A script or a weekend tool | `VISION.md` alone, with "Done when", "Rules to prove" and "Pieces" |
| `medium` | One app or service | All four, with a design of 1 to 3 pages |
| `large` | Several apps, a server, money or personal data | All four, with one record for each decision and spikes before the design |

A small idea still names its rules to prove, so read `proofs.md` for it.
Remove the last three sections of the template for a medium or large idea: they belong to later documents.

## Add the check

The first change to the repository holds the vision and these files, and nothing else:

- `scripts/plan-first.sh` and `scripts/proofs.sh`, copied from this skill's `scripts/`.
- `.github/workflows/plan-first.yml`, copied from `assets/plan-first.yml`. On another host, run the same two scripts in its own pipeline.
- `AGENTS.md`, with the block from `assets/plan-first-block.md`. `CLAUDE.md` holds the line `@AGENTS.md`, so both read one text.

GitHub stops a merge on a failed check only where the repository requires that check.
Ask the owner before you turn that on. A free account can require it only in a public repository.

A public repository is readable by anyone, now and later. Keep private names, addresses, keys and customer data out of every document.

## Sources

- The pitch's parts, problem, appetite, solution, rabbit holes and no-gos: [Shape Up, Write the Pitch](https://basecamp.com/shapeup/1.5-chapter-06).
- Principles as tests that accept or resist a change: [kunchenguid/vision](https://github.com/kunchenguid/vision). It reads merged history, so run it later, when there is some.
- The decision at the end: the idea assessment of [spec-kit](https://github.com/github/spec-kit).
- A list of what the idea will not do, and why: [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills).
- Scaling the planning to the size: [BMAD-METHOD](https://github.com/bmad-code-org/BMAD-METHOD), and Google's mini design docs in [Design Docs at Google](https://www.industrialempathy.com/posts/design-docs-at-google/).
