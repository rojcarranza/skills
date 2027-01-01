# Stage 5: build

One pull request for each piece, in the plan's order.
Set up the project's commands, checks and `AGENTS.md` rules before or with piece 1.
For an iOS app, set up its build and test runs as the next section says.

## Build and test runs of an iOS app

First look for an iOS run kit the owner already has: a page `docs/IOS-RUNS.md` in one of their other projects, with its scripts in that project's `ios/Tools/`.
Look in the folders beside this project, then in the owner's other repositories. If you find none, ask the owner once which project has that page.

- **There is one**: follow its section "Using the scripts in another app" with piece 1. Copy the scripts unchanged, edit only the file that names the app, and put every build and test run through them. Write no simulator script of your own.
- **There is none**: set up plain `xcodebuild` runs.

Tell the owner which page you followed. Ask them before scripts from a private project go into a public one.

## For each piece

1. Run `sh scripts/plan-first.sh status`. It names the next piece and its rules.
2. Start it once the pieces it needs are merged, in a branch of its own.
3. Prove its rules, as `proofs.md` says. For a Lean rule, write the definitions and the theorem before the product code: a rule that cannot be proved is a fault in the design, and it is cheaper to find first.
4. Write the code and its tests.
5. Tie each proof to the code: the same cases for a Lean rule, a replay of the broken order for a TLA+ rule.
6. Mark the piece `[x]` in the build plan, `docs/BUILD-PLAN.md` or `docs/internal/build-plan.md`, in the same pull request. The check refuses product code that finishes no piece.
7. Run `sh scripts/plan-first.sh guard origin/main` and `sh scripts/proofs.sh`. Put the output of both in the pull request, with the output of the piece's own check.
8. The owner merges it. Then stop, or start the next piece if they asked for that.

A piece is done when its check passes and `proofs.sh` accepts its rules. Until then say what is missing, in its words.

## When something changes

- **The build changes the plan or the design in detail**, such as a folder's name: update the document in the same pull request, with a decision record where it matters.
- **A rule turns out wrong, or cannot be proved**: stop the piece. Put up a pull request with documents alone that changes the rule and says why. The owner's merge decides.
- **The owner wants something new**: add it to the PRD and as a piece in the plan, with documents alone, before anything is built.
- **A fix is needed while pieces are open**: add it as a piece of its own, with the rules it touches.

## At the end

Compare the merged code with the PRD, the design and the plan.
List each requirement that is missing, partly built or built differently, with evidence, and add it as a piece.
Repeat until nothing is missing. `status` then names stage 6.

## Sources

- Small changes that stand alone: [Google, small CLs](https://google.github.io/eng-practices/review/developer/small-cls.html).
- A check the agent can run, evidence in place of claims, review against the spec: [Claude Code best practices](https://code.claude.com/docs/en/best-practices).
- Comparing code with the spec at the end: `converge` in the [spec-kit quickstart](https://github.github.io/spec-kit/quickstart.html).
- No code before an approved design: [obra/superpowers](https://github.com/obra/superpowers).
- Titles that drive the release: [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/).
- What belongs in `AGENTS.md`: [agents.md](https://agents.md/) and [GitHub's study of 2,500 files](https://github.blog/ai-and-ml/github-copilot/how-to-write-a-great-agents-md-lessons-from-over-2500-repositories/).
