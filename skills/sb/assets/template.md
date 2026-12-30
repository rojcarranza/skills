# <TICKET-ID> / <Title>

> **Goal:** <Who gets what, in one sentence.>

## Questions for the team

- **Q1 <One decision or fact, as a question?>** Today <what happens now>, so <why it matters>. We suggest <answer>, because <reason>. Decides: <role>.

## Acceptance Criteria

- [ ] **AC1** <Their own words.>
- [ ] **AC2** <Their own words, with a vague one.> *(settled: <what it means>)*
- [ ] **AC3** <One they forgot.> *(proposed)*

## Design

```mermaid
flowchart LR
  A[<what starts it>] --> B[<step or part>]
  B --> C{<what decides>}
  C -->|<one way>| D[<end>]
  C -->|<other way>| E[<end>]
```

<The same in words, in one to three sentences, with what changes from today.>

## Core tasks

Test command: `<command>`.

- [ ] **T1** <What it does, in words a teammate follows>, in `<path>`. For AC1. Done when: TC-1 and TC-2 pass.
- [ ] **T2** <What it does>, in `<path>`. For AC2, after T1 and Q1. Done when: TC-3 passes.

## Testing

| Test Case ID | Situation | Expected result | Shows | Result |
|---|---|---|---|---|
| TC-1 | <the normal case> | <what happens> | AC1 | |
| TC-2 | <a failure> | <what happens> | AC1 | |
| TC-3 | <the normal case> | <what happens> | AC2 | |
| TC-4 | <the real system, tried by a person: the steps> | <what they see> | AC2 | |

## Notes

- Risk: <what could go wrong, and how you would notice>
- Not in this ticket: <what a reader could expect and will not get>
- Not checked: <what was not read, or could not be>

---

## For the agent

- **Status:** waiting for Q1
- **Agreed:** not yet
- **Repositories:** <only with more than one: each name, its folder and its test command>
- **Today:** <how it works before this change, with `path:line`>
- **Keep working:** <what sits next to this change and must not change>

**Decisions**

- **D1 <What was decided.>** <Why.> Not chosen: <the other way>. For T1.

**Rules**

- Build only when Status says agreed, or building. Do the tasks in order.
- After each task, before the next, write on this page what is done, met and found.
- Never change what was agreed: an answer, a criterion, a task, a decision or an expected result. If what you find is against one, or a task needs a fact only a person has, stop that task, ask it under **Questions for the team**, and tell the person.
- Build nothing that Notes put outside this ticket.
- This page is private. Unless you know that only the team can read the repository, keep the ticket's text, its key and customers' names out of code, test data, branch names, commits, pull requests and issues.
