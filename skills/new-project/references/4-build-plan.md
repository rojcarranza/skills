# Stage 4: build plan

Writes `docs/BUILD-PLAN.md`, or `docs/internal/build-plan.md` where the project keeps its documents there, from `assets/BUILD-PLAN.md`.
It cuts the design into pieces that each merge on their own, each with a check that passes or fails, in the order they need each other.
Its approval starts the build.

## Steps

1. Make piece 1 a thin slice that works from end to end. It creates the planned code structure.
2. Give each piece what it needs, the rules it touches, a check the agent can run itself, and "done when".
3. Name every rule of the design in at least one piece, or write `none` where a piece touches no rule. The check refuses a rule no piece names.
4. Put a rule with the first piece whose code could break it, and again with each later piece that could.
5. Draw which piece needs which, in Mermaid.
6. List the steps only the owner can do: accounts, payments, signing, store listings.
7. Mark the parts to cut first with `~`.
8. Ask for approval, then stop.

One piece is one task and one pull request. If a piece needs two, split it in the plan.
A piece that touches money, personal data, security or a migration gets an independent review: say so in the table.

The check reads the columns `Done`, `#`, `Piece` and `Rules` of the table under "Pieces", so keep their names.

## Sources

- Tasks derived from the plan: [spec-kit](https://github.com/github/spec-kit).
- Independent tasks grouped by what they need: [Kiro specs](https://kiro.dev/docs/specs/).
- One slice first, scopes, and `~` for nice-to-haves: [Shape Up](https://basecamp.com/shapeup).
- Alpha, beta and general release: the [KEP template](https://github.com/kubernetes/enhancements/blob/master/keps/NNNN-kep-template/README.md).
