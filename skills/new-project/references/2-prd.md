# Stage 2: PRD

Writes `docs/PRD.md`, or `docs/internal/prd.md` where the project keeps its documents there, from `assets/PRD.md`.
It says what the product does, for whom, and how you will know it is done. It makes no technology choice.
A small idea has none: its "done when" list is in `VISION.md`.

## Steps

1. Draft the PRD from the merged vision.
2. Test the riskiest assumption before the PRD is approved, because each round changes the PRD.
   - With screens: clickable wireframes of every screen, with its empty, loading and error states. Draw what a person can tap before how it looks.
   - Without screens: a spike, the smallest code that answers one risky question.
3. Write down each round in `docs/prototype/`, from `assets/prototype-round.md`, and carry what it changed into the PRD.
4. Ask for approval after the last round, then stop.

Prototype and spike code stays in `docs/prototype/` and is thrown away. No build piece copies it.
Skip the round only when there are no screens and no technical unknown, and say so in the PRD.

## What makes it ready

- Each feature has an ID, a priority and acceptance criteria as "Given a state, when an action, then a result".
- Non-goals name things that could well be goals and are left out on purpose.
- "Release 1 is done when" is a list somebody can check.
- Write each rule that must always hold as one plain sentence, such as "A customer never gets back more than they paid". The design takes its rules to prove from these.

## Sources

- Summary, motivation, goals, non-goals and user stories: the [Kubernetes KEP template](https://github.com/kubernetes/enhancements/blob/master/keps/NNNN-kep-template/README.md).
- Describing the feature as if it had shipped: the [Rust RFC template](https://github.com/rust-lang/rfcs/blob/master/0000-template.md).
- What a non-goal is: [Design Docs at Google](https://www.industrialempathy.com/posts/design-docs-at-google/).
- Given, when, then: the [Gherkin reference](https://cucumber.io/docs/gherkin/reference/).
- Throwaway prototypes that test the riskiest assumption: [GOV.UK, how the alpha phase works](https://www.gov.uk/service-manual/agile-delivery/how-the-alpha-phase-works).
- Marks for what is undecided: [spec-kit](https://github.com/github/spec-kit).
- Numbered questions, each with its own recommended answer: [mattpocock/skills](https://github.com/mattpocock/skills).
