# <Project>: design

Status: draft

## 1. Context and scope

<A Mermaid diagram: the system, its users and the systems around it.>

## 2. Goals and non-goals

<Link the PRD. Add only what the design sets itself.>

## 3. Constraints

## 4. Solution in short

<The few ideas everything else follows from.>

## 5. Building blocks

<A Mermaid diagram: apps, services, databases.>

### 5.1 Code structure

A plan. Build piece 1 creates it.
It starts from <the toolchain's default layout>.

```text
<project>/
  src/          <building block>
  tests/        <what is tested here>
  proofs/       the rules of section 10.1 in Lean and TLA+
  docs/         the planning documents
```

| Folder | Building block | Rule its code keeps |
|---|---|---|

Structure decision: <why this shape, and what was rejected>

## 6. Main flows

<Sequence diagrams for the three to five flows that matter most.>

## 7. Data and interfaces

## 8. Deployment

## 9. Security, privacy, accessibility and languages

## 10. Tests and proofs

<Which kinds of test there are, and what runs them.>

### 10.1 Rules to prove

<!-- One plain sentence for each rule. Tool: TLA+ for a state machine, Lean for logic and invariants.
     With no such rule, replace the table with one line that starts with "None:" and says why.
     A project that joined with code adds a column "Covers": the paths of each rule's code, or none. -->

| Rule | In plain words | Tool |
|---|---|---|
| R1 | <What must hold for every input.> | Lean |
| R2 | <What must hold in every order of events.> | TLA+ |

### 10.2 Five questions

<!-- One row for each rule of 10.1, and one for each kind of data the design saves. Fill every cell. -->

| Rule or saved data | Lost, late or twice | Same moment | Person leaves | Fails halfway | Another form |
|---|---|---|---|---|---|
| R1 | <What happens.> | <What happens.> | <What is left, where, and who can see it.> | <What is left, and what the program says.> | <What happens.> |
| <Kind of data> | <What happens.> | <What happens.> | <What is left, where, and who can see it.> | <What is left, and what the program says.> | <What happens.> |

## 11. Rollout and rollback

## 12. Alternatives considered

## 13. Risks and open questions

[NEEDS CLARIFICATION: <question>]

## 14. Glossary
