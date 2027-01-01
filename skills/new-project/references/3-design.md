# Stage 3: design

Writes `docs/ARCHITECTURE.md`, or `docs/internal/architecture.md` where the project keeps its documents there, from `assets/ARCHITECTURE.md`, and one record for each significant decision in `docs/decisions/`, or `docs/internal/decisions/` beside such a design, from `assets/decision.md`.
It says how the system delivers what the PRD asks, with the trade-offs and the ways you rejected.
Where the solution has no real trade-off, a design of one page is enough. The rules to prove and the five questions stay in it.

## Steps

1. Draft the design from the merged PRD. Draw the context, the building blocks and the main flows in Mermaid.
2. Plan the code structure in section 5.1. Create none of its folders.
3. List the rules to prove in section 10.1 and answer the five questions in section 10.2, as below.
4. Write a TLA+ spec for each state machine now, in `proofs/tla/`, and run `sh scripts/proofs.sh`. A spec needs no product code, and an order that breaks the design is cheapest to find here.
5. Write the decision records.
6. List any change the design needs in the PRD, and ask before you make it.
7. Ask for approval, then stop.

Keep the design under about 20 pages. Move the rest into `docs/design/`, one file for each area, and link it.

## Rules to prove

Go through the PRD and the design, and list:

- every state machine: anything with states and events, such as an order, a sync, a retry, a sign-in or a queue. Tool: TLA+.
- every piece of core logic, strict invariant and business rule: anything that must hold for every input, such as amounts, limits, permissions, merging, or reading back what was written. Tool: Lean.

| Rule | In plain words | Tool |
|---|---|---|
| R1 | A customer never gets back more than they paid. | Lean |
| R2 | An order ships only after it is paid. | TLA+ |

Each rule is one sentence the owner would agree with, taken from the PRD and never from code.
The owner reads and approves these sentences, because no tool can tell whether a rule says what they meant.
A rule that needs both tools is two rules.
Where nothing in the project has such a rule, write one line in place of the table: `None: <why>`. The owner approves that line with the design.

## Five questions

Answer these for each rule and for each kind of data the design saves, one row each:

1. **Lost, late or twice:** what happens when an answer is lost, comes late or comes twice?
2. **Same moment:** what happens when two people or devices do this at the same moment?
3. **Person leaves:** when the person leaves, signs out, is removed or deletes their account, what is left, where, and who can still see it?
4. **Fails halfway:** when the step fails or is killed halfway, what is left, and what does the program say?
5. **Another form:** what happens when the input comes in another form, such as a cut-off file or another kind of address?

Fill every cell. Where something cannot happen, say why.
An answer that must hold every time is a rule: add it to section 10.1.

## Code structure

Start from the layout the language or framework already uses, and add only the folders the design needs.
Draw the tree two levels deep. Map each folder to a building block, with any rule its code must keep.
Name no files, classes or functions. The first build piece creates the folders.

## Decision records

Number them in order and never reuse a number. Mark a replaced record "superseded by NNNN" and keep it.
Small calls can share one table. A project that already keeps records in `docs/adr/` keeps that folder.

## Sources

- Context, goals, trade-offs, alternatives, length, and when to write none: [Design Docs at Google](https://www.industrialempathy.com/posts/design-docs-at-google/).
- The sections: [arc42](https://arc42.org/overview), and its [building block view](https://docs.arc42.org/section-5/) for mapping code to blocks.
- The diagrams: the [C4 model](https://c4model.com/), with a [container diagram](https://c4model.com/diagrams/container) for every team and no code diagrams.
- Test plan, rollout and rollback: the [KEP template](https://github.com/kubernetes/enhancements/blob/master/keps/NNNN-kep-template/README.md).
- A planned tree with a structure decision: the [spec-kit plan template](https://github.com/github/spec-kit/blob/main/templates/plan-template.md).
- Plain layouts: [Go modules](https://go.dev/doc/modules/layout), [Russ Cox on project-layout](https://github.com/golang-standards/project-layout/issues/117), [Cargo](https://doc.rust-lang.org/cargo/guide/project-layout.html).
- Decision records: [Michael Nygard](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions), [MADR](https://adr.github.io/madr/).
